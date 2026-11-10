from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import text

from backend.web_api.auth import CurrentUser, Database, OptionalUser, require_action_header

router = APIRouter(prefix="/recommendations", tags=["recommendations"])
ActionHeader = Annotated[None, Depends(require_action_header)]


class RecommendationInput(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class NewRecommendation(RecommendationInput):
    movie_id: Annotated[int, Field(gt=0, le=2147483647)]


class RecommendationScore(BaseModel):
    rating: Annotated[int, Field(strict=True, ge=1, le=100)]


# ----------------------------------------------------------------------------
# 1. Pull member recommendations and their scores
# ----------------------------------------------------------------------------

@router.get("")
def list_recommendations(
    response: Response, db: Database, user: OptionalUser,
    movie_id: int | None = None, user_id: int | None = None,
    page: int = Query(1, ge=1, le=100000),
):
    # 1.1. The response includes the viewer's own score when signed in.
    # Keep that viewer-specific response out of the browser and shared caches.
    response.headers["Cache-Control"] = "private, no-store"
    # 1.2. Read the recommendation average from its own scores.
    with db.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT r.recommendation_id, r.movie_id, m.title AS movie_title,
                       r.user_id, u.profile_name, r.title, r.body, r.created_at,
                       (SELECT AVG(s.rating) FROM RecommendationRatings AS s
                        WHERE s.recommendation_id = r.recommendation_id) AS average_score,
                       (SELECT COUNT(*) FROM RecommendationRatings AS s
                        WHERE s.recommendation_id = r.recommendation_id) AS score_count,
                       mine.rating AS my_score
                FROM Recommendations AS r
                JOIN Users AS u ON u.user_id = r.user_id
                JOIN Movies AS m ON m.movie_id = r.movie_id
                LEFT JOIN RecommendationRatings AS mine
                    ON mine.recommendation_id = r.recommendation_id AND mine.user_id = :viewer
                WHERE (:movie_id IS NULL OR r.movie_id = :movie_id)
                  AND (:user_id IS NULL OR r.user_id = :user_id)
                ORDER BY r.created_at DESC, r.recommendation_id DESC
                LIMIT 20 OFFSET :offset
            """),
            {"viewer": user.user_id if user else None, "movie_id": movie_id,
             "user_id": user_id, "offset": (page - 1) * 20},
        ).mappings()
        return [dict(row) for row in rows]


# ----------------------------------------------------------------------------
# 2. Write a recommendation or edit one the signed-in user owns
# ----------------------------------------------------------------------------

@router.post("", status_code=201)
def create_recommendation(submission: NewRecommendation, user: CurrentUser, db: Database, _csrf: ActionHeader):
    with db.begin() as conn:
        movie = conn.execute(
            text("SELECT movie_id FROM Movies WHERE movie_id = :movie_id"), {"movie_id": submission.movie_id},
        ).first()
        if movie is None:
            raise HTTPException(404, "Movie not found")
        # 2.1. Take the author ID from the session before inserting the recommendation.
        result = conn.execute(
            text("""
                INSERT INTO Recommendations (user_id, movie_id, title, body)
                VALUES (:user_id, :movie_id, :title, :body)
            """),
            {**submission.model_dump(), "user_id": user.user_id},
        )
        return {"recommendation_id": result.lastrowid}


@router.put("/{recommendation_id}", status_code=204)
def edit_recommendation(
    recommendation_id: int, submission: RecommendationInput, user: CurrentUser, db: Database, _csrf: ActionHeader,
):
    with db.begin() as conn:
        # 2.2. Lock the row while checking ownership and writing the edit.
        owner = conn.execute(
            text("SELECT user_id FROM Recommendations WHERE recommendation_id = :id FOR UPDATE"),
            {"id": recommendation_id},
        ).scalar_one_or_none()
        if owner is None:
            raise HTTPException(404, "Recommendation not found")
        if owner != user.user_id:
            raise HTTPException(403, "You cannot edit this recommendation")
        conn.execute(
            text("""
                UPDATE Recommendations SET title = :title, body = :body
                WHERE recommendation_id = :id AND user_id = :user_id
            """),
            {**submission.model_dump(), "id": recommendation_id, "user_id": user.user_id},
        )


# ----------------------------------------------------------------------------
# 3. Score another member's recommendation
# ----------------------------------------------------------------------------

@router.put("/{recommendation_id}/score", status_code=204)
def score_recommendation(
    recommendation_id: int, submission: RecommendationScore, user: CurrentUser, db: Database, _csrf: ActionHeader,
):
    with db.begin() as conn:
        owner = conn.execute(
            text("SELECT user_id FROM Recommendations WHERE recommendation_id = :id FOR SHARE"),
            {"id": recommendation_id},
        ).scalar_one_or_none()
        if owner is None:
            raise HTTPException(404, "Recommendation not found")
        if owner == user.user_id:
            raise HTTPException(403, "You cannot score your own recommendation")
        # 3.1. Add the member's score on the first request or replace their previous score.
        conn.execute(
            text("""
                INSERT INTO RecommendationRatings (recommendation_id, user_id, rating)
                VALUES (:id, :user_id, :rating)
                ON DUPLICATE KEY UPDATE rating = :rating
            """),
            {"id": recommendation_id, "user_id": user.user_id, "rating": submission.rating},
        )
