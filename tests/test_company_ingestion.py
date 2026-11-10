"""Exercise real ingestion with an isolated database and mocked TMDB responses."""

import importlib
import os
import unittest
from unittest.mock import patch

from requests import Response
from requests.exceptions import HTTPError
from sqlalchemy import create_engine, event, text


with patch.dict(os.environ, {"TMDB_BEARER_TOKEN": "test-token"}):
    ingestion_module = importlib.import_module("backend.data_ingestion.movies.ingestion_process")


def company(company_id=420, name="Example Studio", logo=None):
    return {"id": company_id, "name": name, "logo_path": logo, "origin_country": "US"}


def movie_payload(companies):
    return {
        "original_title": "Example Movie",
        "original_language": "en",
        "release_date": "2026-01-01",
        "overview": "Example",
        "poster_path": "/poster.jpg",
        "genres": [],
        "origin_country": ["US"],
        "production_companies": companies,
        "spoken_languages": [],
    }


def credits_payload(movie_id):
    return {"id": movie_id, "cast": [], "crew": []}


class CompanyIngestionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        with self.engine.begin() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")
            conn.exec_driver_sql("""CREATE TABLE Movies (
                movie_id INTEGER PRIMARY KEY, tmdb_id INTEGER UNIQUE,
                title TEXT, original_language TEXT, release_date TEXT,
                description TEXT, poster_url TEXT)""")
            conn.exec_driver_sql("CREATE TABLE Genres (genre_id INTEGER PRIMARY KEY, name TEXT)")
            conn.exec_driver_sql("""CREATE TABLE Countries (
                country_id INTEGER PRIMARY KEY, country_code TEXT UNIQUE, name TEXT)""")
            conn.exec_driver_sql("""CREATE TABLE MovieOriginCountries (
                movie_id INTEGER REFERENCES Movies(movie_id),
                country_id INTEGER REFERENCES Countries(country_id),
                PRIMARY KEY (movie_id, country_id))""")
            conn.exec_driver_sql("""CREATE TABLE Languages (
                language_id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL)""")
            conn.exec_driver_sql("""CREATE TABLE MovieLanguages (
                movie_id INTEGER REFERENCES Movies(movie_id),
                language_id INTEGER REFERENCES Languages(language_id),
                PRIMARY KEY (movie_id, language_id))""")
            conn.exec_driver_sql("""CREATE TABLE MovieGenres (
                movie_id INTEGER REFERENCES Movies(movie_id),
                genre_id INTEGER REFERENCES Genres(genre_id),
                PRIMARY KEY (movie_id, genre_id))""")
            conn.exec_driver_sql("""CREATE TABLE ProductionCompanies (
                company_id INTEGER PRIMARY KEY, tmdb_company_id INTEGER UNIQUE NOT NULL,
                name TEXT NOT NULL, logo_path TEXT, origin_country TEXT)""")
            conn.exec_driver_sql("""CREATE TABLE MovieProductionCompanies (
                movie_id INTEGER REFERENCES Movies(movie_id),
                company_id INTEGER REFERENCES ProductionCompanies(company_id),
                PRIMARY KEY (movie_id, company_id))""")
            for table, key, junction, extra in (
                ("Actors", "actor_id", "MovieActors", "popularity REAL"),
                ("Directors", "director_id", "MovieDirectors", "birth_date DATE"),
                ("Writers", "writer_id", "MovieWriters", "birth_date DATE"),
            ):
                conn.exec_driver_sql(f"""CREATE TABLE {table} (
                    {key} INTEGER PRIMARY KEY, tmdb_person_id INTEGER UNIQUE NOT NULL,
                    name TEXT NOT NULL, {extra})""")
                conn.exec_driver_sql(f"""CREATE TABLE {junction} (
                    movie_id INTEGER REFERENCES Movies(movie_id),
                    {key} INTEGER REFERENCES {table}({key}),
                    PRIMARY KEY (movie_id, {key}))""")

    def tearDown(self):
        self.engine.dispose()

    def run_ingestion(self, ids, payload=None, fetch=None, credits=None, *, reprocess_existing=False):
        def response(movie_id, credit, **_options):
            if credit == 1:
                return credits(movie_id) if credits else credits_payload(movie_id)
            return fetch(movie_id, credit) if fetch else payload

        with patch.object(ingestion_module, "create_engine", return_value=self.engine), \
             patch.object(ingestion_module, "get_specific_movie", side_effect=response), \
             patch.dict(os.environ, {"TRACKER_DB_PASSWORD": "test", "DATABASE_NAME": "test"}):
            ingestion_module.ingestion(ids, reprocess_existing=reprocess_existing)

    def rows(self, sql):
        with self.engine.connect() as conn:
            return conn.execute(text(sql)).all()

    def test_new_reused_duplicate_and_same_name_companies(self):
        payload = movie_payload([company(), company(), company(421, logo="/logo.png")])
        self.run_ingestion([100, 101], payload)
        self.assertEqual(self.rows("SELECT tmdb_company_id, name, logo_path, origin_country "
                                   "FROM ProductionCompanies ORDER BY tmdb_company_id"),
                         [(420, "Example Studio", None, "US"),
                          (421, "Example Studio", "/logo.png", "US")])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieProductionCompanies"), [(4,)])
        # The existing-movie skip should not insert duplicate companies or links.
        self.run_ingestion([100, 101], payload)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieProductionCompanies"), [(4,)])

    def test_reprocess_existing_movie_keeps_local_id_and_unique_links(self):
        payload = movie_payload([company(), company()])
        payload["genres"] = [{"id": 28, "name": "Action"}] * 2
        payload["origin_country"] = ["US", "US"]
        payload["spoken_languages"] = [{"iso_639_1": "en", "english_name": "English", "name": "English"}] * 2
        self.run_ingestion([100, 100], payload, credits=self.people_credits)
        movie_id, = self.rows("SELECT movie_id FROM Movies WHERE tmdb_id = 100")[0]

        with self.engine.begin() as conn:
            conn.exec_driver_sql("CREATE TABLE Ratings (movie_id INTEGER REFERENCES Movies(movie_id), rating INTEGER)")
            conn.execute(text("INSERT INTO Ratings VALUES (:movie_id, 85)"), {"movie_id": movie_id})
            conn.execute(text("DELETE FROM MovieDirectors WHERE movie_id = :movie_id"), {"movie_id": movie_id})

        # Reprocessing fills the missing link and leaves stored movie data intact.
        payload["original_title"] = "Different title from TMDB"
        for _ in range(2):
            self.run_ingestion([100], payload, credits=self.people_credits, reprocess_existing=True)

        self.assertEqual(self.rows("SELECT movie_id, title FROM Movies"), [(movie_id, "Example Movie")])
        self.assertEqual(self.rows("SELECT movie_id, rating FROM Ratings"), [(movie_id, 85)])
        for table, count in (
            ("MovieGenres", 1), ("MovieProductionCompanies", 1), ("MovieOriginCountries", 1),
            ("MovieLanguages", 1), ("MovieActors", 2), ("MovieDirectors", 1), ("MovieWriters", 1),
        ):
            self.assertEqual(self.rows(f"SELECT COUNT(*) FROM {table}"), [(count,)], table)

    def test_preloaded_company_uses_local_id(self):
        with self.engine.begin() as conn:
            conn.execute(text("INSERT INTO ProductionCompanies (company_id, tmdb_company_id, name) "
                              "VALUES (7, 420, 'Existing Studio')"))
        self.run_ingestion([100], movie_payload([company()]))
        self.assertEqual(self.rows("SELECT company_id FROM MovieProductionCompanies"), [(7,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM ProductionCompanies"), [(1,)])

    def test_cache_miss_checks_database(self):
        def fetch(movie_id, credit):
            # Simulate a company committed after this run's preload snapshot.
            with self.engine.begin() as conn:
                conn.execute(text("INSERT INTO ProductionCompanies (company_id, tmdb_company_id, name) "
                                  "VALUES (9, 420, 'Existing Studio')"))
            return movie_payload([company()])

        self.run_ingestion([100], fetch=fetch)
        self.assertEqual(self.rows("SELECT company_id FROM MovieProductionCompanies"), [(9,)])

    def test_link_failure_rolls_back_new_company(self):
        def fail_link(conn, cursor, statement, parameters, context, executemany):
            if "INSERT INTO MovieProductionCompanies" in statement:
                raise RuntimeError("Simulated junction insert failure")

        event.listen(self.engine, "before_cursor_execute", fail_link)
        payload = movie_payload([company()])
        payload["genres"] = [{"id": 28, "name": "Action"}]
        with self.assertRaisesRegex(RuntimeError, "Simulated junction"):
            self.run_ingestion([100], payload)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM ProductionCompanies"), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieProductionCompanies"), [(0,)])
        # All table functions now share the movie transaction.
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Movies"), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Genres"), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieGenres"), [(0,)])

    def test_genre_cache_reuse_across_movies(self):
        payload = movie_payload([company()])
        payload["genres"] = [{"id": 28, "name": "Action"}]
        self.run_ingestion([100, 101], payload)
        self.assertEqual(self.rows("SELECT name FROM Genres"), [("Action",)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieGenres"), [(2,)])

    def test_later_movie_failure_preserves_previously_committed_movie(self):
        def fetch(movie_id, credit):
            if movie_id == 101:
                def fail_link(conn, cursor, statement, parameters, context, executemany):
                    if "INSERT INTO MovieProductionCompanies" in statement:
                        raise RuntimeError("Second movie failure")
                event.listen(self.engine, "before_cursor_execute", fail_link)
            payload = movie_payload([company(420 if movie_id == 100 else 421)])
            payload["genres"] = [{"id": 28, "name": "Action"}]
            return payload

        with self.assertRaisesRegex(RuntimeError, "Second movie"):
            self.run_ingestion([100, 101], fetch=fetch)
        self.assertEqual(self.rows("SELECT tmdb_id FROM Movies"), [(100,)])
        self.assertEqual(self.rows("SELECT tmdb_company_id FROM ProductionCompanies"), [(420,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieGenres"), [(1,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieProductionCompanies"), [(1,)])

    def test_recovery_retries_failed_page_and_unfinished_movies(self):
        from backend.data_ingestion.movies import get_ids, recover, run

        attempts = []
        response = Response()
        response.status_code = 503

        def fetch_page(page, **_options):
            if page == 1:
                return {"results": [{"id": movie_id} for movie_id in (100, 101, 102)]}
            if not attempts:
                raise HTTPError(response=response)
            return {"results": [{"id": 103}, {"id": 101}]}

        def fetch_movie(movie_id, credit, **_options):
            if credit:
                return credits_payload(movie_id)
            return movie_payload([company()])

        def fail_second_movie(conn, cursor, statement, parameters, context, executemany):
            if "INSERT INTO MovieProductionCompanies" in statement and parameters[0] == 2:
                raise RuntimeError("Simulated failed movie write")

        def save_attempt(_path, _total, _stages, status, _movie_count, **report):
            attempt = {"attempt": len(attempts) + 1, "status": status, **report}
            attempts.append(attempt)
            return attempt

        with (
            patch.object(get_ids, "get_movie_catalog_page", side_effect=fetch_page) as catalog,
            patch.object(ingestion_module, "create_engine", return_value=self.engine),
            patch.object(ingestion_module, "get_specific_movie", side_effect=fetch_movie) as movies,
            patch.object(run, "save_attempt", side_effect=save_attempt),
            patch.object(recover, "load_attempts", return_value=attempts),
            patch.dict(os.environ, {"TRACKER_DB_PASSWORD": "test", "DATABASE_NAME": "test"}),
        ):
            event.listen(self.engine, "before_cursor_execute", fail_second_movie)
            with self.assertRaisesRegex(RuntimeError, "failed movie write"):
                run.run_batch([1, 2])
            event.remove(self.engine, "before_cursor_execute", fail_second_movie)
            self.assertEqual(self.rows("SELECT tmdb_id FROM Movies"), [(100,)])
            self.assertEqual(attempts[0]["catalog"]["page_failures"][2]["http_status"], 503)
            self.assertEqual(attempts[0]["recovery"], {
                "pending_pages": [2], "pending_movie_ids": [101, 102],
                "processed_movies": 1, "skipped_movies": 0,
                "failure": {"stage": "insert_production_companies_and_movie_production_companies",
                            "movie_id": 101, "error_type": "RuntimeError"},
            })

            catalog.reset_mock()
            movies.reset_mock()
            with patch("sys.argv", ["recover", "1"]):
                recover.main()
            catalog.assert_called_once_with(2, raise_on_error=True)
            self.assertEqual([call.args[0] for call in movies.call_args_list], [101, 101, 102, 102, 103, 103])
            self.assertEqual(self.rows("SELECT tmdb_id FROM Movies ORDER BY tmdb_id"), [(100,), (101,), (102,), (103,)])
            self.assertEqual(attempts[1]["recovery"], {
                "pending_pages": [], "pending_movie_ids": [], "processed_movies": 3,
                "skipped_movies": 0, "recovery_of": 1,
            })

    def test_empty_company_list(self):
        self.run_ingestion([100], movie_payload([]))
        self.assertEqual(self.rows("SELECT COUNT(*) FROM ProductionCompanies"), [(0,)])

    def test_countries_insert_and_reuse_for_multiple_movies(self):
        payload = movie_payload([])
        payload["origin_country"] = ["US", "CA"]
        self.run_ingestion([100, 101], payload)
        self.assertEqual(self.rows("SELECT country_code, name FROM Countries ORDER BY country_code"),
                         [("CA", "Canada"), ("US", "United States of America")])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieOriginCountries"), [(4,)])

    def test_unknown_country_rolls_back_the_movie(self):
        payload = movie_payload([])
        payload["origin_country"] = ["US", "NOT_A_COUNTRY"]
        with self.assertRaises(KeyError):
            self.run_ingestion([100], payload)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Movies"), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Countries"), [(0,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieOriginCountries"), [(0,)])

    def test_spoken_languages_insert_and_reuse_across_movies(self):
        payload = movie_payload([])
        payload["spoken_languages"] = [
            {"iso_639_1": "en", "english_name": "English", "name": "English"},
            {"iso_639_1": "es", "english_name": "Spanish", "name": "Español"},
        ]
        self.run_ingestion([100, 101], payload)
        self.assertEqual(self.rows("SELECT name FROM Languages ORDER BY name"),
                         [("English",), ("Español",)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieLanguages"), [(4,)])

    def test_preloaded_language_uses_local_id(self):
        with self.engine.begin() as conn:
            conn.execute(text("INSERT INTO Languages (language_id, name) VALUES (8, 'English')"))
        payload = movie_payload([])
        payload["spoken_languages"] = [
            {"iso_639_1": "en", "english_name": "English", "name": "English"},
        ]
        self.run_ingestion([100], payload)
        self.assertEqual(self.rows("SELECT language_id FROM MovieLanguages"), [(8,)])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Languages"), [(1,)])

    def test_language_link_failure_rolls_back_all_movie_sections(self):
        def fail_link(conn, cursor, statement, parameters, context, executemany):
            if "INSERT INTO MovieLanguages" in statement:
                raise RuntimeError("Language junction failure")

        event.listen(self.engine, "before_cursor_execute", fail_link)
        payload = movie_payload([company()])
        payload["genres"] = [{"id": 28, "name": "Action"}]
        payload["spoken_languages"] = [
            {"iso_639_1": "en", "english_name": "English", "name": "English"},
        ]
        with self.assertRaisesRegex(RuntimeError, "Language junction"):
            self.run_ingestion([100], payload)
        for table in ("Movies", "Genres", "MovieGenres", "ProductionCompanies",
                      "MovieProductionCompanies", "Countries", "MovieOriginCountries",
                      "Languages", "MovieLanguages"):
            self.assertEqual(self.rows("SELECT COUNT(*) FROM " + table), [(0,)], table)

    def people_credits(self, movie_id):
        return {
            "id": movie_id,
            "cast": [
                {"id": 10, "name": "Same Name", "popularity": 4.5, "known_for_department": "Acting"},
                {"id": 10, "name": "Same Name", "popularity": 4.5, "known_for_department": "Acting"},
                {"id": 11, "name": "Same Name", "popularity": 2.0, "known_for_department": "Acting"},
            ],
            "crew": [
                {"id": 10, "name": "Same Name", "department": "Directing", "job": "Director"},
                {"id": 10, "name": "Same Name", "department": "Directing", "job": "Director"},
                {"id": 10, "name": "Same Name", "department": "Writing", "job": "Screenplay"},
                {"id": 10, "name": "Same Name", "department": "Writing", "job": "Story"},
                {"id": 20, "name": "Assistant", "department": "Directing", "job": "Assistant Director"},
                {"id": 30, "name": "Camera", "department": "Camera", "job": "Camera Operator"},
            ],
        }

    def test_people_roles_deduplication_and_reuse(self):
        self.run_ingestion([100, 101], movie_payload([]), credits=self.people_credits)
        self.assertEqual(self.rows("SELECT tmdb_person_id, name FROM Actors ORDER BY tmdb_person_id"),
                         [(10, "Same Name"), (11, "Same Name")])
        self.assertEqual(self.rows("SELECT COUNT(*) FROM MovieActors"), [(4,)])
        for table, junction in (("Directors", "MovieDirectors"), ("Writers", "MovieWriters")):
            self.assertEqual(self.rows("SELECT tmdb_person_id, birth_date FROM " + table), [(10, None)])
            self.assertEqual(self.rows("SELECT COUNT(*) FROM " + junction), [(2,)])

    def test_people_database_lookup_reuses_local_ids(self):
        with self.engine.begin() as conn:
            for table, key in (("Actors", "actor_id"), ("Directors", "director_id"), ("Writers", "writer_id")):
                conn.execute(text(f"INSERT INTO {table} ({key}, tmdb_person_id, name) "
                                  "VALUES (77, 10, 'Previously saved')"))
        self.run_ingestion([100], movie_payload([]), credits=self.people_credits)
        self.assertEqual(self.rows("SELECT actor_id FROM MovieActors ORDER BY actor_id"), [(77,), (78,)])
        self.assertEqual(self.rows("SELECT director_id FROM MovieDirectors"), [(77,)])
        self.assertEqual(self.rows("SELECT writer_id FROM MovieWriters"), [(77,)])

    def test_writer_failure_rolls_back_all_previous_sections(self):
        def fail_writer(conn, cursor, statement, parameters, context, executemany):
            if "INSERT INTO MovieWriters" in statement:
                raise RuntimeError("Writer junction failure")

        event.listen(self.engine, "before_cursor_execute", fail_writer)
        payload = movie_payload([company()])
        payload["genres"] = [{"id": 28, "name": "Action"}]
        payload["spoken_languages"] = [
            {"iso_639_1": "en", "english_name": "English", "name": "English"},
        ]
        with self.assertRaisesRegex(RuntimeError, "Writer junction"):
            self.run_ingestion([100], payload, credits=self.people_credits)
        for table in ("Movies", "Genres", "MovieGenres", "ProductionCompanies",
                      "MovieProductionCompanies", "Countries", "MovieOriginCountries",
                      "Languages", "MovieLanguages", "Actors", "MovieActors",
                      "Directors", "MovieDirectors", "Writers", "MovieWriters"):
            self.assertEqual(self.rows("SELECT COUNT(*) FROM " + table), [(0,)], table)

    def test_missing_or_mismatched_credits_fail_before_writes(self):
        for value in (None, {"id": 999, "cast": [], "crew": []}):
            with self.subTest(credits=value), self.assertRaises(ValueError):
                self.run_ingestion([100], movie_payload([]), credits=lambda movie_id: value)
            self.assertEqual(self.rows("SELECT COUNT(*) FROM Movies"), [(0,)])

    def test_invalid_credit_model_fails_before_writes(self):
        from pydantic import ValidationError

        def invalid_credits(movie_id):
            result = self.people_credits(movie_id)
            del result["cast"][0]["id"]
            return result

        with self.assertRaises(ValidationError):
            self.run_ingestion([100], movie_payload([]), credits=invalid_credits)
        self.assertEqual(self.rows("SELECT COUNT(*) FROM Movies"), [(0,)])


if __name__ == "__main__":
    unittest.main()
