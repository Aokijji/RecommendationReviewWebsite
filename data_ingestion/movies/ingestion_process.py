# Hidden password for database connection
import os
from dotenv import load_dotenv
from urllib.parse import quote_plus

from sqlalchemy import text, create_engine, bindparam
import mysql.connector

from api.tmdb_client import get_specific_movie

from data_ingestion.movies.get_ids import pull_movie_ids
from data_ingestion.benchmarking.runtime import timer

from data_ingestion.movies.pydantic_models import (
    CastMember,
    CrewMember,
    Genre,
    MovieCredits,
    MovieId,
    MovieInfo,
    ProductionCountry,
    SpokenLanguages,
)
# -------------------------------
#  Pull & Insertion Function
# -------------------------------

'''
Build code for a individual loop that:
1. Create a loop that:

    - for every movie url/ Call the function for the json 
        - unpack the json using its relative pydantic model
        - create sql alchemy engine
        - Get the movie information and inserts into both the base and junction table if necessary
            - 
        - Get the credits information and inserts into both the base and junction table if necessary
'''
def ingestion(movie_ids, stages=None):
    # Share the caller's timing dictionary; allow ingestion(movie_ids) too.
    if stages is None:
        stages = {}

    # 1. Cache Initialization
    movie_cache = {}
    genre_cache = {}

    # 2. SQLAlchemy engine created
    load_dotenv()
    password = quote_plus(os.environ["TRACKER_DB_PASSWORD"])
    database = quote_plus(os.environ["DATABASE_NAME"])
    engine = create_engine(f"mysql+mysqlconnector://root:{password}@localhost/{database}")

    # 3. Transform movie_ids into a updated deduplicated list, Preload small tables into cache, Update the movies id list

    with timer("preload", stages):
        # Remove duplicates from the incoming IDs.
        movie_ids = list(dict.fromkeys(movie_ids))

        id_query = text(
            """SELECT tmdb_id 
            FROM Movies 
            WHERE tmdb_id IN :movie_ids"""
        ).bindparams(bindparam("movie_ids", expanding=True))


        # queries for preloading
        existing_genres_query = text(""" SELECT name, genre_id
                                        FROM Genres
                                    """)

        # Preload necessary data
        with engine.connect() as conn:
            existing_ids = set(
                conn.execute(id_query, {"movie_ids": movie_ids}).scalars()
            )

            # Update Genre cache
            existing_genres = conn.execute(existing_genres_query)
            genre_cache = {row.name: row.genre_id
                           for row in existing_genres}


        



        # Keep only movies that aren't already in the database.
        new_movie_ids = [
            movie_id for movie_id in movie_ids
            if movie_id not in existing_ids
        ]


    for movie_id in new_movie_ids:
        # -------------------------------
        # Pull and Insert Movie Information
        # -------------------------------

        # Check if movie in cache
        if movie_id in movie_cache:
            continue

        

        # API call and store it in standard_result, Unpack json movie page
        with timer("get_movies", stages):
            standard_result = get_specific_movie(movie_id, 0)
            unpacked_standard_result = MovieInfo(**standard_result)
        

        with timer("insert_movies", stages):
            # 1. Pull and Store Movie information for Movie table
        
            # Pull movie information
            tmdb_id = movie_id 
            movie_title = unpacked_standard_result.original_title
            movie_language = unpacked_standard_result.original_language
            release_date = unpacked_standard_result.release_date
            movie_overview = unpacked_standard_result.overview
            movie_poster = unpacked_standard_result.poster_path

            # - Query to insert into movies table
            movie_query = text("""  INSERT INTO Movies (tmdb_id, title, original_language, release_date, description, poster_url)
                                    VALUES (:tmdb_id, :movie_title, :movie_language, :release_date, :movie_overview, :movie_poster)""")

            # - Open a connection, execute the query, and store the movie auto incremented id
            with engine.begin() as conn:
                movie_result = conn.execute(movie_query,{
                    "tmdb_id": tmdb_id,
                    "movie_title": movie_title,
                    "movie_language": movie_language,
                    "release_date": release_date,
                    "movie_overview": movie_overview,
                    "movie_poster": movie_poster 
                    })
                movie_autoinc_id = movie_result.lastrowid

        # - Add movie to the cache
        # movie_cache[movie_id] = movie_autoinc_id Add this after all movie relation ships are finished

        
        # 2. Pull and Store Genres in database/ Insert into MovieGenre junction table
    
        with timer("insert_genres_and_movie_genres", stages):
            for genre in unpacked_standard_result.genres:
                # Pull genre name
                genre_name = genre.name
                # Check if genre name is in cache
                if genre_name in genre_cache:
                    # insert into the moviegenre table using the 
                    movie_genre_query = text("""INSERT INTO MovieGenres (movie_id, genre_id)
                                                VALUES (:movie_autoinc_id, :genre_autoinc_id)
                                                """)
                    # Open connection and 
                    with engine.begin() as conn:
                        movie_genre_result = conn.execute(movie_genre_query,{
                                            "movie_autoinc_id": movie_autoinc_id,
                                            "genre_autoinc_id": genre_cache[genre_name]
                                            })
                else:
                    genre_query = text("""INSERT INTO Genres (name)
                                      VALUES (:genre_name)""")

                    movie_genre_query = text(""" INSERT INTO MovieGenres (movie_id, genre_id)
                                            VALUES (:movie_autoinc_id, :genre_autoinc_id)
                                            """)

                    with engine.begin() as conn:
                        # Store genre into the genre table
                        genre_result = conn.execute(genre_query, {"genre_name" : genre_name})
                        genre_autoinc_id = genre_result.lastrowid

                        movie_genre_result = conn.execute(movie_genre_query,{
                            "movie_autoinc_id": movie_autoinc_id,
                            "genre_autoinc_id": genre_autoinc_id
                            })
                    
                    # Add new genre to the cache
                    genre_cache[genre_name] = genre_autoinc_id
                    



