from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text

from backend.web_api.auth import CurrentUser, Database, OptionalUser, require_action_header

router = APIRouter(prefix="/people", tags=["people"])
ActionHeader = Annotated[None, Depends(require_action_header)]


# ----------------------------------------------------------------------------
# 1. Search members and rank reviewers
# ----------------------------------------------------------------------------

@router.get("")
def search_people(db: Database, q: str = Query("", max_length=100), page: int = Query(1, ge=1, le=100000)):
    # 1.1. Search display names and select only the fields shown on public profiles.
    with db.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT user_id, profile_name, profile_pic_url
                FROM Users
                WHERE LOCATE(:query, profile_name) > 0 OR :query = ''
                ORDER BY profile_name, user_id LIMIT 20 OFFSET :offset
            """),
            {"query": q.strip(), "offset": (page - 1) * 20},
        ).mappings()
        return [dict(row) for row in rows]


@router.get("/leaderboard")
def leaderboard(db: Database):
    # 1.2. Rank reviewers by the scores other people give their recommendations.
    # Use the number of scores to break ties between equal averages.
    with db.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT u.user_id, u.profile_name, u.profile_pic_url,
                       AVG(s.rating) AS average_score, COUNT(*) AS score_count
                FROM RecommendationRatings AS s
                JOIN Recommendations AS r ON r.recommendation_id = s.recommendation_id
                JOIN Users AS u ON u.user_id = r.user_id
                WHERE s.user_id <> r.user_id
                GROUP BY u.user_id, u.profile_name, u.profile_pic_url
                ORDER BY average_score DESC, score_count DESC, u.user_id
                LIMIT 20
            """),
        ).mappings()
        return [dict(row) for row in rows]


# ----------------------------------------------------------------------------
# 2. Pull follow information and public profiles
# ----------------------------------------------------------------------------

@router.get("/following")
def list_following(user: CurrentUser, db: Database):
    with db.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT u.user_id, u.profile_name
                FROM UserFollows AS f JOIN Users AS u ON u.user_id = f.followed_id
                WHERE f.follower_id = :user_id
                ORDER BY u.profile_name, u.user_id
            """),
            {"user_id": user.user_id},
        ).mappings()
        return [dict(row) for row in rows]


@router.get("/{user_id}")
def get_profile(user_id: int, response: Response, db: Database, viewer: OptionalUser):
    # 2.1. The follower count is public. The follow button depends on who is viewing the profile.
    response.headers["Cache-Control"] = "private, no-store"
    with db.connect() as conn:
        profile = conn.execute(
            text("""
                SELECT u.user_id, u.profile_name, u.profile_pic_url,
                       (SELECT COUNT(*) FROM UserFollows WHERE followed_id = u.user_id) AS follower_count,
                       EXISTS(SELECT 1 FROM UserFollows
                              WHERE followed_id = u.user_id AND follower_id = :viewer) AS is_following
                FROM Users AS u WHERE u.user_id = :user_id
            """),
            {"user_id": user_id, "viewer": viewer.user_id if viewer else None},
        ).mappings().first()
        if profile is None:
            raise HTTPException(404, "Member not found")
        return {**profile, "is_following": bool(profile["is_following"])}


# ----------------------------------------------------------------------------
# 3. Follow or unfollow a reviewer using the signed-in user's ID
# ----------------------------------------------------------------------------

@router.put("/{user_id}/follow", status_code=204)
def follow(user_id: int, user: CurrentUser, db: Database, _csrf: ActionHeader):
    if user_id == user.user_id:
        raise HTTPException(400, "You cannot follow yourself")
    with db.begin() as conn:
        target = conn.execute(
            text("SELECT user_id FROM Users WHERE user_id = :user_id FOR SHARE"), {"user_id": user_id},
        ).first()
        if target is None:
            raise HTTPException(404, "Member not found")
        # 3.1. Keep one row for this pair even if the same follow request comes in again.
        conn.execute(
            text("""
                INSERT INTO UserFollows (follower_id, followed_id) VALUES (:viewer, :user_id)
                ON DUPLICATE KEY UPDATE followed_id = :user_id
            """),
            {"viewer": user.user_id, "user_id": user_id},
        )


@router.delete("/{user_id}/follow", status_code=204)
def unfollow(user_id: int, user: CurrentUser, db: Database, _csrf: ActionHeader):
    # 3.2. Remove only the link between this viewer and the requested reviewer.
    with db.begin() as conn:
        conn.execute(
            text("DELETE FROM UserFollows WHERE follower_id = :viewer AND followed_id = :user_id"),
            {"viewer": user.user_id, "user_id": user_id},
        )
