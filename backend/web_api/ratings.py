from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.web_api.auth import CurrentUser, Database, require_action_header


# ----------------------------------------------------------------------------
# 1. Set up the rating routes and validate the request fields
# ----------------------------------------------------------------------------

router = APIRouter(prefix="/ratings", tags=["ratings"])


class RatingInput(BaseModel):
    rating: Annotated[int, Field(strict=True, ge=1, le=100)]
    review: Annotated[str, Field(max_length=10000)] | None = None

    @field_validator("review")
    @classmethod
    def strip_review(cls, review: str | None) -> str | None:
        # 1.1. Treat a blank review as a score-only rating.
        return (review.strip() or None) if review is not None else None


class CreateRatingInput(RatingInput):
    movie_id: Annotated[int, Field(strict=True, gt=0, le=2147483647)]


class Rating(RatingInput):
    rating_id: int
    movie_id: int
    user_id: int


# ----------------------------------------------------------------------------
# 2. Insert a rating for the signed-in user
# ----------------------------------------------------------------------------

@router.post("", status_code=201)
def create_rating(
    submission: CreateRatingInput,
    user: CurrentUser,
    db: Database,
    _csrf: Annotated[None, Depends(require_action_header)],
) -> Rating:
    # 2.1. Use the user ID that FastAPI got from the verified session.
    values = {**submission.model_dump(), "user_id": user.user_id}
    with db.begin() as conn:
        # 2.2. Check that the requested movie exists before inserting the rating.
        movie_exists = conn.execute(
            text("SELECT movie_id FROM Movies WHERE movie_id = :movie_id"),
            {"movie_id": submission.movie_id},
        ).first()
        if movie_exists is None:
            raise HTTPException(status_code=404, detail="Movie not found")
        # 2.3. Insert the rating and store its auto-incremented ID.
        try:
            result = conn.execute(
                text("""
                    INSERT INTO Ratings (movie_id, user_id, rating, review)
                    VALUES (:movie_id, :user_id, :rating, :review)
                """),
                values,
            )
        except IntegrityError as exc:
            if getattr(exc.orig, "errno", None) == 1062:
                raise HTTPException(status_code=409, detail="You already rated this movie") from exc
            raise
        rating_id = result.lastrowid
    return Rating(rating_id=rating_id, **values)


# 2.4. Pull the viewer's saved score so the form can choose between creating and editing it.
@router.get("/mine/{movie_id}")
def get_my_rating(movie_id: int, user: CurrentUser, db: Database) -> Rating | None:
    with db.connect() as conn:
        row = conn.execute(
            text("""
                SELECT rating_id, movie_id, user_id, rating, review
                FROM Ratings WHERE movie_id = :movie_id AND user_id = :user_id
            """),
            {"movie_id": movie_id, "user_id": user.user_id},
        ).mappings().first()
    return Rating.model_validate(row) if row is not None else None


# ----------------------------------------------------------------------------
# 3. Update a rating owned by the signed-in user
# ----------------------------------------------------------------------------

@router.put("/{rating_id}")
def update_rating(
    rating_id: Annotated[int, Path(gt=0, le=2147483647)],
    submission: RatingInput,
    user: CurrentUser,
    db: Database,
    _csrf: Annotated[None, Depends(require_action_header)],
) -> Rating:
    with db.begin() as conn:
        # 3.1. Match both the rating ID from the URL and the user ID from the session.
        conn.execute(
            text("""
                UPDATE Ratings SET rating = :rating, review = :review
                WHERE rating_id = :rating_id AND user_id = :user_id
            """),
            {**submission.model_dump(), "rating_id": rating_id, "user_id": user.user_id},
        )
        # 3.2. Pull the row to tell a missing rating from one owned by someone else.
        # The same score and review can be submitted again and still succeed.
        rating = conn.execute(
            text("""
                SELECT rating_id, movie_id, user_id, rating, review
                FROM Ratings WHERE rating_id = :rating_id
            """),
            {"rating_id": rating_id},
        ).mappings().first()
        if rating is None:
            raise HTTPException(status_code=404, detail="Rating not found")
        if rating["user_id"] != user.user_id:
            raise HTTPException(status_code=403, detail="You cannot edit this rating")
    return Rating.model_validate(rating)
