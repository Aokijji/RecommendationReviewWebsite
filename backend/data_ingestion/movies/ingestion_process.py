# Hidden password for database connection
import os
from dotenv import load_dotenv
from urllib.parse import quote_plus

from sqlalchemy import text, create_engine, bindparam
import mysql.connector

from backend.data_ingestion.clients.tmdb_client import get_specific_movie

from backend.data_ingestion.movies.get_ids import pull_movie_ids
from backend.data_ingestion.benchmarking.runtime import timer

from backend.data_ingestion.movies.pydantic_models import (
    CastMember,
    CrewMember,
    Genre,
    MovieCredits,
    MovieId,
    MovieInfo,
    SpokenLanguages,
)

from backend.data_ingestion.movies.reference_names import country_names



# -------------------------------
#  Pull & Insertion Function
# -------------------------------

'''
Repeatable steps for a lookup table and its movie junction table:
1. Add the shared cache in STAGE 1, before the movie loop.
   Use stable key -> local database ID. Example: country_code -> country_id.
   Keep the cache variable name consistent in setup, preload, copy, and update.
2. Add a SELECT query in STAGE 3 for the cache key and local ID columns.
   Example: SELECT country_code, country_id FROM Countries.
3. Execute the preload query and build the shared cache dictionary.
   Example: country_cache = {row.country_code: row.country_id for row in rows}.
4. Define a table function alongside insert_genres and insert_companies.
   Pass conn, the LOCAL movie ID, this movie's item list, and the working cache.
   Example: insert_countries(conn, movie_autoinc_id, country_codes, country_cache).
   A reference dictionary such as country_names may be imported or passed too.
5. Inside ingestion's movie loop, copy the shared cache BEFORE engine.begin().
   Example: working_countries = country_cache.copy().
6. Inside the EXISTING movie transaction, add the section timer and helper call.
   Pass the same conn, movie_autoinc_id, unpacked_standard_result.origin_country,
   and working_countries. Do not open another engine.begin() inside the helper.
7. In the helper, loop over the supplied items and get each stable key.
   origin_country contains strings such as "US"; companies/genres are objects.
8. If the key is cached, reuse its local ID. Otherwise resolve/insert the row
   and capture lastrowid. With a full preload and one writer, cache contents
   represent the existing rows. For partial caches/concurrent writers, a miss
   requires a database lookup/conflict strategy before assuming absence.
9. Supply every required base-table column on insertion.
   Example: country_code plus country_names[country_code] for Countries.name.
   country_names maps code -> display name; country_cache maps code -> local ID.
   Handle an unknown reference code explicitly instead of inventing its name.
10. In BOTH branches, insert the movie/entity junction using the LOCAL IDs.
    An existing entity still needs a relationship to this movie. Decide how to
    handle duplicate input/existing pairs if the section must support them.
11. Add newly resolved IDs to the helper's cache parameter, which is the WORKING
    copy passed by ingestion, not the original shared dictionary.
12. AFTER the outer engine.begin() block exits successfully, publish the copy.
    Example: country_cache.update(working_countries). If any helper fails, the
    movie transaction rolls back and this shared-cache update is not reached.
13. Check new and cached entities, empty input, and whole-movie rollback.
    Add duplicate/rerun checks when those inputs are supported. Stage timers
    exclude the shared commit; the overall pipeline timer includes it.

Country reference: backend/data_ingestion/movies/reference_names.py supplies country_names.
Companies use TMDB company IDs. People need stable TMDB person IDs in both their
models and schema before matching reliably; names alone are not identities.
See TODO.md for unfinished sections. These steps do not mark them implemented.

'''
# ----------------------------------------------------------------------------
# Table functions: use the same connection for the current movie
# ----------------------------------------------------------------------------

def insert_movie(conn, movie_id, unpacked_standard_result):
    # 4.1.3. Pull movie information
    tmdb_id = movie_id
    movie_title = unpacked_standard_result.original_title
    movie_language = unpacked_standard_result.original_language
    release_date = unpacked_standard_result.release_date
    movie_overview = unpacked_standard_result.overview
    movie_poster = unpacked_standard_result.poster_path

    # 4.1.4. Insert into movies table query
    movie_query = text("""  INSERT INTO Movies (tmdb_id, title, original_language, release_date, description, poster_url)
                            VALUES (:tmdb_id, :movie_title, :movie_language, :release_date, :movie_overview, :movie_poster)""")

    # 4.1.5. Open a connection, execute the query, and store the movie auto incremented id
    # Use the connection supplied by ingestion().
    movie_result = conn.execute(movie_query,{
        "tmdb_id": tmdb_id,
        "movie_title": movie_title,
        "movie_language": movie_language,
        "release_date": release_date,
        "movie_overview": movie_overview,
        "movie_poster": movie_poster
        })
    movie_autoinc_id = movie_result.lastrowid

    return movie_autoinc_id


def insert_genres(conn, movie_autoinc_id, genres, genre_cache):
    for genre in genres:
        # 4.2.1. Pull genre name
        genre_name = genre.name
        # 4.2.2. Check if genre name is in cache
        if genre_name in genre_cache:
            # 4.2.3. insert into the moviegenre table using the
            movie_genre_query = text("""INSERT INTO MovieGenres (movie_id, genre_id)
                                        VALUES (:movie_autoinc_id, :genre_autoinc_id)
                                        """)
            # 4.2.4. Open connection and query genres into table
            # Use the connection supplied by ingestion().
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

            # Use the connection supplied by ingestion().
            # 4.2.5. Store genre into the genre table
            genre_result = conn.execute(genre_query, {"genre_name" : genre_name})
            genre_autoinc_id = genre_result.lastrowid

            movie_genre_result = conn.execute(movie_genre_query,{
                "movie_autoinc_id": movie_autoinc_id,
                "genre_autoinc_id": genre_autoinc_id
                })

            # 4.2.6. Add new genre to the cache
            genre_cache[genre_name] = genre_autoinc_id


def insert_companies(conn, movie_autoinc_id, companies, production_companies_cache):
    seen_company_ids = set()
    for company in companies:
        # 4.3.1. Pull company information; the cache key is the TMDB ID.
        tmdb_company_id = company.id
        company_logo = company.logo_path
        company_country = company.origin_country
        company_name = company.name

        if tmdb_company_id in seen_company_ids:
            continue
        seen_company_ids.add(tmdb_company_id)

        # 4.3.2. Resolve the company and its movie link in one transaction.
        # Use the connection supplied by ingestion().
        if tmdb_company_id in production_companies_cache:
            company_autoinc_id = production_companies_cache[tmdb_company_id]
        else:
            # A cache miss does not prove the company is absent.
            existing_company_query = text("""
                SELECT company_id FROM ProductionCompanies
                WHERE tmdb_company_id = :tmdb_company_id
            """)
            company_autoinc_id = conn.execute(
                existing_company_query,
                {"tmdb_company_id": tmdb_company_id},
            ).scalar_one_or_none()

            if company_autoinc_id is None:
                company_query = text("""
                    INSERT INTO ProductionCompanies
                        (tmdb_company_id, name, logo_path, origin_country)
                    VALUES
                        (:tmdb_company_id, :company_name, :company_logo, :company_country)
                """)
                company_result = conn.execute(company_query, {
                    "tmdb_company_id": tmdb_company_id,
                    "company_name": company_name,
                    "company_logo": company_logo,
                    "company_country": company_country,
                })
                company_autoinc_id = company_result.lastrowid

        # 4.3.3. Both cached and newly resolved companies need a link.
        existing_link_query = text("""
            SELECT company_id FROM MovieProductionCompanies
            WHERE movie_id = :movie_autoinc_id
              AND company_id = :company_autoinc_id
        """)
        link_parameters = {
            "movie_autoinc_id": movie_autoinc_id,
            "company_autoinc_id": company_autoinc_id,
        }
        if conn.execute(existing_link_query, link_parameters).scalar_one_or_none() is None:
            company_movies_query = text("""
                INSERT INTO MovieProductionCompanies (movie_id, company_id)
                VALUES (:movie_autoinc_id, :company_autoinc_id)
            """)
            conn.execute(company_movies_query, link_parameters)

        # 4.3.4. Publish the ID only after the transaction commits.
        # This updates the working copy; ingestion publishes it after the outer commit.
        production_companies_cache[tmdb_company_id] = company_autoinc_id
        
def insert_countries(conn, movie_autoinc_id, country_codes, countries_cache, country_names):
    # 4.4.1. Loop through the movie's origin-country codes, e.g. "US".
    for country_code in country_codes:
        # 4.4.2. Prepare the junction query for cached and new countries.
        country_movie_query = text("""INSERT INTO movieorigincountries (movie_id, country_id)
                                          VALUES (:movie_autoinc_id, :country_autoinc_id)""")
        # 4.4.3. Check the working cache and reuse the local country ID.
        if country_code in countries_cache:
            country_autoinc_id = countries_cache[country_code]
            
        else:
            # 4.4.4. Insert the missing country using its code and reference name.
            country_query = text("""INSERT INTO countries (name, country_code)
                                    VALUES (:country_name, :country_code)""")
          
            
            country_result = conn.execute(country_query, {"country_name": country_names[country_code],
                                                         "country_code": country_code})
                                         
            # 4.4.5. Store the new country's auto incremented ID for the junction.
            country_autoinc_id = country_result.lastrowid
            
                                    
        # 4.4.6. Link the movie and country using local IDs in both cases.
        # Use the connection supplied by ingestion().
        conn.execute(country_movie_query, { "movie_autoinc_id": movie_autoinc_id,
                                            "country_autoinc_id": country_autoinc_id
                                                })
        # 4.4.7. Update the working copy; ingestion publishes it after commit.
        countries_cache[country_code] = country_autoinc_id
                                    
              


def insert_languages(conn, movie_autoinc_id, languages, language_cache):
    # 4.5.1. Prepare the junction query for cached and new languages.
    language_movie_query = text("""INSERT INTO MovieLanguages (movie_id, language_id)
                                  VALUES (:movie_autoinc_id, :language_autoinc_id)""")

    for language in languages:
        # 4.5.2. Pull the name from the spoken-language model.
        # The current Languages table stores names, not language codes.
        language_name = language.name

        # 4.5.3. Reuse the local ID or insert the missing language.
        if language_name in language_cache:
            language_autoinc_id = language_cache[language_name]
        else:
            language_query = text("""INSERT INTO Languages (name)
                                     VALUES (:language_name)""")
            language_result = conn.execute(language_query, {
                "language_name": language_name,
            })
            language_autoinc_id = language_result.lastrowid

        # 4.5.4. Link the current movie in both cases using local IDs.
        conn.execute(language_movie_query, {
            "movie_autoinc_id": movie_autoinc_id,
            "language_autoinc_id": language_autoinc_id,
        })

        # 4.5.5. Update the working copy; ingestion publishes it after commit.
        language_cache[language_name] = language_autoinc_id


def insert_actors(conn, movie_autoinc_id, cast, actor_cache):
    # 4.6.1. Process each TMDB person once for this movie and role.
    seen_person_ids = set()
    for person in cast:
        tmdb_person_id = person.id
        if tmdb_person_id in seen_person_ids:
            continue
        seen_person_ids.add(tmdb_person_id)

        # 4.6.2. Reuse the working cache or check the database by TMDB ID.
        if tmdb_person_id in actor_cache:
            person_autoinc_id = actor_cache[tmdb_person_id]
        else:
            existing_person_query = text("""SELECT actor_id FROM Actors
                                            WHERE tmdb_person_id = :tmdb_person_id""")
            person_autoinc_id = conn.execute(existing_person_query, {
                "tmdb_person_id": tmdb_person_id,
            }).scalar_one_or_none()

            if person_autoinc_id is None:
                person_query = text("""INSERT INTO Actors (tmdb_person_id, name, popularity)
                                       VALUES (:tmdb_person_id, :person_name, :popularity)""")
                person_result = conn.execute(person_query, {
                    "tmdb_person_id": tmdb_person_id,
                    "person_name": person.name,
                    "popularity": person.popularity,
                })
                person_autoinc_id = person_result.lastrowid

        # 4.6.3. Link the current movie using local database IDs.
        person_movie_query = text("""INSERT INTO MovieActors (movie_id, actor_id)
                                    VALUES (:movie_autoinc_id, :person_autoinc_id)""")
        conn.execute(person_movie_query, {
            "movie_autoinc_id": movie_autoinc_id,
            "person_autoinc_id": person_autoinc_id,
        })

        # 4.6.4. Update the working copy; ingestion publishes it after commit.
        actor_cache[tmdb_person_id] = person_autoinc_id


def insert_directors(conn, movie_autoinc_id, crew, director_cache):
    # 4.7.1. Process each TMDB person once for this movie and role.
    seen_person_ids = set()
    for person in crew:
        if person.job != "Director":
            continue
        tmdb_person_id = person.id
        if tmdb_person_id in seen_person_ids:
            continue
        seen_person_ids.add(tmdb_person_id)

        # 4.7.2. Reuse the working cache or check the database by TMDB ID.
        if tmdb_person_id in director_cache:
            person_autoinc_id = director_cache[tmdb_person_id]
        else:
            existing_person_query = text("""SELECT director_id FROM Directors
                                            WHERE tmdb_person_id = :tmdb_person_id""")
            person_autoinc_id = conn.execute(existing_person_query, {
                "tmdb_person_id": tmdb_person_id,
            }).scalar_one_or_none()

            if person_autoinc_id is None:
                # Credits do not include birth dates; leave birth_date null.
                person_query = text("""INSERT INTO Directors (tmdb_person_id, name)
                                       VALUES (:tmdb_person_id, :person_name)""")
                person_result = conn.execute(person_query, {
                    "tmdb_person_id": tmdb_person_id,
                    "person_name": person.name,
                })
                person_autoinc_id = person_result.lastrowid

        # 4.7.3. Link the current movie using local database IDs.
        person_movie_query = text("""INSERT INTO MovieDirectors (movie_id, director_id)
                                    VALUES (:movie_autoinc_id, :person_autoinc_id)""")
        conn.execute(person_movie_query, {
            "movie_autoinc_id": movie_autoinc_id,
            "person_autoinc_id": person_autoinc_id,
        })

        # 4.7.4. Update the working copy; ingestion publishes it after commit.
        director_cache[tmdb_person_id] = person_autoinc_id


def insert_writers(conn, movie_autoinc_id, crew, writer_cache):
    # 4.8.1. Process each TMDB person once for this movie and role.
    seen_person_ids = set()
    for person in crew:
        if person.department != "Writing":
            continue
        tmdb_person_id = person.id
        if tmdb_person_id in seen_person_ids:
            continue
        seen_person_ids.add(tmdb_person_id)

        # 4.8.2. Reuse the working cache or check the database by TMDB ID.
        if tmdb_person_id in writer_cache:
            person_autoinc_id = writer_cache[tmdb_person_id]
        else:
            existing_person_query = text("""SELECT writer_id FROM Writers
                                            WHERE tmdb_person_id = :tmdb_person_id""")
            person_autoinc_id = conn.execute(existing_person_query, {
                "tmdb_person_id": tmdb_person_id,
            }).scalar_one_or_none()

            if person_autoinc_id is None:
                # Credits do not include birth dates; leave birth_date null.
                person_query = text("""INSERT INTO Writers (tmdb_person_id, name)
                                       VALUES (:tmdb_person_id, :person_name)""")
                person_result = conn.execute(person_query, {
                    "tmdb_person_id": tmdb_person_id,
                    "person_name": person.name,
                })
                person_autoinc_id = person_result.lastrowid

        # 4.8.3. Link the current movie using local database IDs.
        person_movie_query = text("""INSERT INTO MovieWriters (movie_id, writer_id)
                                    VALUES (:movie_autoinc_id, :person_autoinc_id)""")
        conn.execute(person_movie_query, {
            "movie_autoinc_id": movie_autoinc_id,
            "person_autoinc_id": person_autoinc_id,
        })

        # 4.8.4. Update the working copy; ingestion publishes it after commit.
        writer_cache[tmdb_person_id] = person_autoinc_id


def ingestion(movie_ids, stages=None):
    # Share the caller's timing dictionary; allow ingestion(movie_ids) too.
    if stages is None:
        stages = {}

    # ============================================================================
    # STAGE 1. Cache Initialization
    # ============================================================================
    movie_cache = {}
    genre_cache = {}
    production_companies_cache = {}  # TMDB company ID -> local company_id
    country_cache = {}
    language_cache = {}
    # People caches resolve IDs on demand rather than preloading all people.
    actor_cache = {}
    director_cache = {}
    writer_cache = {}
    

    # ============================================================================
    # STAGE 2. SQLAlchemy engine created
    # ============================================================================
    load_dotenv()
    password = quote_plus(os.environ["TRACKER_DB_PASSWORD"])
    database = quote_plus(os.environ["DATABASE_NAME"])
    engine = create_engine(f"mysql+mysqlconnector://root:{password}@localhost/{database}")

    # ============================================================================
    # STAGE 3. Transform movie_ids into a updated deduplicated list, Preload small tables into cache, Update the movies id list
    # ============================================================================

    with timer("preload", stages):
        # 3.1. Remove duplicates from the incoming IDs.
        movie_ids = list(dict.fromkeys(movie_ids))

        id_query = text(
            """SELECT tmdb_id 
            FROM Movies 
            WHERE tmdb_id IN :movie_ids"""
        ).bindparams(bindparam("movie_ids", expanding=True))


        # 3.2. queries for preloading

        # 3.2.1 genres query
        existing_genres_query = text(""" SELECT name, genre_id
                                        FROM Genres
                                    """)
        # 3.2.2 production companies query
        existing_production_companies_query = text(""" SELECT tmdb_company_id, company_id
                                            FROM ProductionCompanies
                                    """)
        # 3.2.3 countries query                  
        existing_countries_query = text("""SELECT country_code, country_id
                                        FROM countries""")
        # 3.2.4. Languages query
        existing_languages_query = text("""SELECT name, language_id
                                           FROM Languages""")
        
        

        # 3.3. Preload necessary data
        with engine.connect() as conn:
            existing_ids = set(
                conn.execute(id_query, {"movie_ids": movie_ids}).scalars()
            )

            # 3.3.1. Update Genre cache
            existing_genres = conn.execute(existing_genres_query)
            genre_cache = {row.name: row.genre_id
                           for row in existing_genres}

            # 3.3.2. Update production company cache by external TMDB ID.
            existing_production_companies = conn.execute(existing_production_companies_query)
            production_companies_cache = {row.tmdb_company_id: row.company_id
                                         for row in existing_production_companies}
                                         
            # 3.3.3 Update countries cache
            existing_countries = conn.execute(existing_countries_query)
            country_cache = {row.country_code: row.country_id
                             for row in existing_countries}
            # 3.3.4. Update languages cache: name -> local language ID.
            existing_languages = conn.execute(existing_languages_query)
            language_cache = {row.name: row.language_id
                              for row in existing_languages}
             


        



        # 3.4. Keep only movies that aren't already in the database.
        new_movie_ids = [
            movie_id for movie_id in movie_ids
            if movie_id not in existing_ids
        ]


    # ============================================================================
    # STAGE 4. Pull and Insert Movie Information
    # ============================================================================
    for movie_id in new_movie_ids:
        # ----------------------------------------------------------------------------
        # 4.1. Pull and Store Movie information for Movie table
        # ----------------------------------------------------------------------------

        # 4.1.1. Check if movie is in cache
        if movie_id in movie_cache:
            continue

        

        # 4.1.2. API call and store it in standard_result, Unpack json movie page
        with timer("get_movies", stages):
            standard_result = get_specific_movie(movie_id, 0)
            unpacked_standard_result = MovieInfo(**standard_result)
        

        # 4.1.2a. Fetch and validate credits before opening the write transaction.
        with timer("get_credits", stages):
            credits_result = get_specific_movie(movie_id, 1)
            if credits_result is None:
                raise ValueError(f"Could not fetch credits for TMDB movie {movie_id}")
            unpacked_credits = MovieCredits(**credits_result)
            if unpacked_credits.id != movie_id:
                raise ValueError(f"Credits do not match TMDB movie {movie_id}")

        # 4.1.3. Keep uncommitted IDs in working cache copies for this movie.
        working_genres = genre_cache.copy()
        working_companies = production_companies_cache.copy()
        working_countries = country_cache.copy()
        working_languages = language_cache.copy()
        working_actors = actor_cache.copy()
        working_directors = director_cache.copy()
        working_writers = writer_cache.copy()

        # 4.1.4. Share one connection and transaction across all table functions.
        with engine.begin() as conn:
            with timer("insert_movies", stages):
                movie_autoinc_id = insert_movie(conn, movie_id, unpacked_standard_result)

            # ----------------------------------------------------------------------------
            # 4.2. Pull and Store Genres in database/ Insert into MovieGenre junction table
            # ----------------------------------------------------------------------------

            with timer("insert_genres_and_movie_genres", stages):
                insert_genres(conn, movie_autoinc_id, unpacked_standard_result.genres, working_genres)

            # ----------------------------------------------------------------------------
            # 4.3 Production companies: pull and store company information/update tables
            # ----------------------------------------------------------------------------

            with timer("insert_production_companies_and_movie_production_companies", stages):
                insert_companies(
                    conn, movie_autoinc_id,
                    unpacked_standard_result.production_companies, working_companies,
                )
                
            with timer("insert_country_and_country_movies", stages):
                insert_countries(conn, movie_autoinc_id, unpacked_standard_result.origin_country, working_countries, country_names)

            # ----------------------------------------------------------------------------
            # 4.5. Spoken languages: pull and store languages/update movie links
            # ----------------------------------------------------------------------------
            with timer("insert_languages_and_movie_languages", stages):
                insert_languages(
                    conn, movie_autoinc_id,
                    unpacked_standard_result.spoken_languages, working_languages,
                )
           

            # ----------------------------------------------------------------------------
            # 4.6. Actors: pull and store people/update movie links
            # ----------------------------------------------------------------------------
            with timer("insert_actors_and_movie_actors", stages):
                insert_actors(conn, movie_autoinc_id, unpacked_credits.cast, working_actors)

            # ----------------------------------------------------------------------------
            # 4.7. Directors: pull and store people/update movie links
            # ----------------------------------------------------------------------------
            with timer("insert_directors_and_movie_directors", stages):
                insert_directors(conn, movie_autoinc_id, unpacked_credits.crew, working_directors)

            # ----------------------------------------------------------------------------
            # 4.8. Writers: pull and store people/update movie links
            # ----------------------------------------------------------------------------
            with timer("insert_writers_and_movie_writers", stages):
                insert_writers(conn, movie_autoinc_id, unpacked_credits.crew, working_writers)

        # 4.4. Update shared caches only after every table's work commits.
        genre_cache.update(working_genres)
        production_companies_cache.update(working_companies)
        country_cache.update(working_countries)
        language_cache.update(working_languages)
        actor_cache.update(working_actors)
        director_cache.update(working_directors)
        writer_cache.update(working_writers)
        

        # 4.1.6. Add movie to the cache
        # movie_cache[movie_id] = movie_autoinc_id Add this after all movie relationships are finished
