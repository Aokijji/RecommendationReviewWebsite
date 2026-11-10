from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import text

from backend.web_api.auth import CurrentUser, Database

router = APIRouter(prefix="/community", tags=["community"])

# ----------------------------------------------------------------------------
# 1. Pull written reviews for the community, a movie, or a profile
# ----------------------------------------------------------------------------

# 1.1. Match each sort option to a fixed SQL clause and break ties by rating ID.
REVIEW_ORDER = {
    "newest": "r.created_at DESC, r.rating_id DESC",
    "highest": "r.rating DESC, r.rating_id DESC",
    "lowest": "r.rating ASC, r.rating_id DESC",
}


@router.get("/reviews")
def list_reviews(
    db: Database,
    movie_id: int | None = None,
    user_id: int | None = None,
    sort: Literal["newest", "highest", "lowest"] = "newest",
    page: int = Query(1, ge=1, le=100000),
):
    # 1.2. Leave a filter empty to include all movies or reviewers.
    # The feed shows written reviews. Score-only ratings still count on the movie page.
    with db.connect() as conn:
        rows = conn.execute(
            text(f"""
                SELECT r.rating_id, r.movie_id, m.title AS movie_title, m.poster_url,
                       r.user_id, u.profile_name, r.rating, r.review, r.created_at
                FROM Ratings AS r
                JOIN Movies AS m ON m.movie_id = r.movie_id
                JOIN Users AS u ON u.user_id = r.user_id
                WHERE NULLIF(TRIM(r.review), '') IS NOT NULL
                  AND (:movie_id IS NULL OR r.movie_id = :movie_id)
                  AND (:user_id IS NULL OR r.user_id = :user_id)
                ORDER BY {REVIEW_ORDER[sort]}
                LIMIT 20 OFFSET :offset
            """),
            {"movie_id": movie_id, "user_id": user_id, "offset": (page - 1) * 20},
        ).mappings()
        return [dict(row) for row in rows]


# ----------------------------------------------------------------------------
# 2. Build the signed-in user's For You list
# ----------------------------------------------------------------------------

@router.get("/for-you")
def for_you(user: CurrentUser, db: Database):
    # 2.1. Start with written reviews for both the user's history and community scores.
    # 2.2. After three written reviews, give more weight to genres from movies rated 70 or higher.
    # 2.3. Leave out movies the user already reviewed. If no genres match, rank by community score.
    with db.connect() as conn:
        rows = conn.execute(
            text("""
                WITH written_reviews AS (
                    SELECT user_id, movie_id, rating FROM Ratings
                    WHERE NULLIF(TRIM(review), '') IS NOT NULL
                ),
                mine AS (
                    SELECT movie_id, rating FROM written_reviews WHERE user_id = :user_id
                ),
                preferences AS (
                    SELECT mg.genre_id, SUM(mine.rating - 69) AS weight
                    FROM mine
                    JOIN MovieGenres AS mg ON mg.movie_id = mine.movie_id
                    WHERE mine.rating >= 70 AND (SELECT COUNT(*) FROM mine) >= 3
                    GROUP BY mg.genre_id
                ),
                affinity AS (
                    SELECT mg.movie_id, SUM(p.weight) AS weight
                    FROM MovieGenres AS mg
                    JOIN preferences AS p ON p.genre_id = mg.genre_id
                    GROUP BY mg.movie_id
                ),
                favorites AS (
                    SELECT movie_id, AVG(rating) AS average_rating, COUNT(*) AS review_count
                    FROM written_reviews
                    GROUP BY movie_id
                )
                SELECT m.movie_id, m.title, m.poster_url, f.average_rating, f.review_count,
                       CASE WHEN a.weight IS NULL THEN 'Community favorite'
                            ELSE 'Similar to movies you rated highly and reviewed' END AS reason
                FROM favorites AS f
                JOIN Movies AS m ON m.movie_id = f.movie_id
                LEFT JOIN affinity AS a ON a.movie_id = f.movie_id
                WHERE NOT EXISTS (SELECT 1 FROM mine WHERE mine.movie_id = f.movie_id)
                ORDER BY COALESCE(a.weight, 0) DESC, f.average_rating DESC,
                         f.review_count DESC, m.movie_id
                LIMIT 4
            """),
            {"user_id": user.user_id},
        ).mappings()
        return [dict(row) for row in rows]
