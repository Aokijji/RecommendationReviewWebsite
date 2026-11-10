from fastapi import FastAPI, HTTPException, Query
from sqlalchemy import text, create_engine

from dotenv import load_dotenv
import os
from urllib.parse import quote_plus

from backend.web_api import auth, community, people, ratings, recommendations

# Create SQL engine for connections
load_dotenv()

password = quote_plus(os.environ["TRACKER_DB_PASSWORD"])
database = quote_plus(os.environ["DATABASE_NAME"])
engine = create_engine(f"mysql+mysqlconnector://root:{password}@localhost/{database}")


# Create the web API application
app = FastAPI(title="Recommendation & Review API", description="An API for managing movie ratings")

# 1. Share the engine with the routers, then register their endpoints on this app.
app.state.engine = engine
for routes in (auth.router, ratings.router, community.router, recommendations.router, people.router):
    app.include_router(routes)

# Pull movies helper function
def pull_movie_page(page):
    # 2. Page 1 starts at offset 0. Each later page skips another 20 rows.
    offset = (page - 1) * 20
    page_query = text("""
                SELECT movie_id, title, poster_url
                FROM movies
                ORDER BY movie_id
                LIMIT 20 OFFSET :offset
                """)

    with engine.begin() as conn:
        result = conn.execute(page_query, {"offset": offset})
        movies = [dict(row) for row in result.mappings()]

    return movies

def pull_individual_movie(movie_id):
    # 3. Pull the movie by its local ID. Include score-only ratings in its public average.
    movie_query = text("""
                    SELECT m.movie_id, m.title, m.original_language, m.release_date,
                           m.description, m.poster_url,
                           (SELECT AVG(rating) FROM Ratings WHERE movie_id = m.movie_id) AS average_rating,
                           (SELECT COUNT(*) FROM Ratings WHERE movie_id = m.movie_id) AS rating_count
                    FROM movies AS m
                    WHERE m.movie_id = :movie_id
                    """)
    with engine.connect() as conn:
        result = conn.execute(movie_query, {"movie_id": movie_id})
        # Pull one row because movie_id is the primary key.
        movie = result.mappings().first()
        return dict(movie) if movie is not None else None


   

# HTTP Endpoint to test the api accepts request
@app.get("/health")
def test_connetivity():
    return {"status": "ok"}

# HTTP Endpoint to get information for a movies page
    # Query paramter will specify the page "?page=2"
@app.get("/movies")
def get_movies_page(page: int = Query(default=1, ge=1, le=107374182)): # FastAPI reads page from the query string
    result = pull_movie_page(page)
    return result

# HTTP Endpoint to get information for a specific movie
@app.get("/movies/{movie_id}")
def get_individual_movie(movie_id: int):
    result = pull_individual_movie(movie_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Movie not found")
    return result


