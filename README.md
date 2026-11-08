# Cross-Category Rating & Recommendation Platform

## Movie-ingestion implementation update — 2026-11-02

The current helper pipeline writes movie, genre, company, origin-country,
spoken-language, actor, director, and writer records/relationships in one
transaction per movie. It validates separate details and credits before writes.
People are matched by unique `tmdb_person_id`; directors use `job == "Director"`
and writers use `department == "Writing"`. Duplicate credits per person/role
are collapsed. Director/writer birth dates remain null.

The people-ID migration in `backend/database/migrations/20261102_people_tmdb_ids.sql`
was applied to the verified-empty people tables in `rr_database_test`.
No live ingestion batch was run for this change. Seventeen isolated tests pass.
See [the controlled MySQL batch check](docs/MYSQL_BATCH_CHECK.md) for the user's
next verification step. Existing movies are still skipped; backfill is not implemented.

This status supersedes older planning sections below where they describe
these table sections as unfinished. `TODO.md` tracks the remaining verification.

This project is a rating and recommendation web platform. It starts with a movie catalog from TMDB and is intended to grow to other categories, such as TV shows, video games, and books.

The movie ingestion work is currently the active part of the project. Its goal is to collect movie IDs from TMDB, request full details for each movie, validate the data, and store it in MySQL.

## Project hierarchy

```text
RecommendationReviewWebsite/
├── backend/
│   ├── web_api/
│   │   └── main.py                  FastAPI application and future routes
│   ├── data_ingestion/
│   │   ├── clients/tmdb_client.py   Outgoing TMDB requests and retries
│   │   ├── movies/
│   │   │   ├── run.py              Ingestion entry point
│   │   │   ├── get_ids.py
│   │   │   ├── ingestion_process.py
│   │   │   ├── pydantic_models.py
│   │   │   ├── reference_names.py
│   │   │   └── queries.py          Existing empty placeholder
│   │   └── benchmarking/
│   │       ├── runtime.py
│   │       └── runs.json           Existing history preserved
│   ├── database/
│   │   ├── connection.py           Shared database connection helper
│   │   └── migrations/
│   └── requirements.txt
├── tests/
├── docs/
├── frontend.py                     Legacy database-read experiment
└── .env                            Local credentials; not committed
```

Both ingestion and the application API are backend responsibilities. They live
in separate packages so starting FastAPI does not start ingestion or require a
TMDB token. `frontend.py` is still the original database-read experiment; no UI
has been implemented by this reorganization.

## Local setup and run commands

Run from the repository root. The local `.venv` is ignored by Git. To recreate it:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

Start the FastAPI development server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --reload
```

Open http://127.0.0.1:8000/docs for the interactive API documentation.

With FastAPI running on port 8000, start the React movie catalog in a second
terminal:

```powershell
cd frontend-preview
npm.cmd run dev
```

Open the local URL printed by Vite. The catalog reads the paginated API
response. Clicking a card opens the movie detail page.

For account and rating endpoints, apply
`backend/database/migrations/20261108_user_sessions.sql` once to the MySQL
database configured by `DATABASE_NAME`. It requires the existing `Users`
table. Rating endpoints also use the existing `Movies` and `Ratings` tables.

- Register at `POST /auth/register` with `email`, `password`, and
  `profile_name`. Passwords must be 15 to 128 characters.
- Log in at `POST /auth/login` with `email` and `password`. The response sets
  the session cookie. Call `GET /me` with that cookie to read your profile.
- Create a rating at `POST /ratings` with `movie_id`, `rating` (1–5), and
  optional `review`. Use `PUT /ratings/{rating_id}` with `rating` and
  `review` to replace the score and review of a rating you own.
- `POST /auth/logout` revokes the current session. Include
  `X-RR-Request: 1` when calling login, logout, or either rating endpoint.
  Keep browser API requests on the same origin, for example through a local
  frontend proxy. Use HTTPS for a deployed site.

Run movie ingestion separately (this performs API requests and database writes):

```powershell
.\.venv\Scripts\python.exe -m backend.data_ingestion.movies.run
```

Preview a TMDB response or run isolated tests:

```powershell
.\.venv\Scripts\python.exe -m backend.data_ingestion.clients.tmdb_client
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The root `.env` stays where it was. Benchmark history now lives in
`backend/data_ingestion/benchmarking/runs.json`; the entry point's relative Path
calculation continues to resolve it after the move. Older external terminal
commands/bookmarks using `data_ingestion.movies...` or `api.tmdb_client` must use
the new module paths above.

## The intended movie pipeline

There are two TMDB ingestion phases:

```text
Phase 1: Discovery
/movie/popular (page 1, page 2, ...)
→ extract unique tmdb_id values

Phase 2: Detail ingestion
/movie/{tmdb_id}?append_to_response=credits
→ validate the full payload with Pydantic
→ insert or reuse normalized MySQL records
→ connect movie rows to genres, actors, directors, writers, languages, and countries
```

`run.py` should coordinate this sequence. It should be the file you run when you want to inspect a JSON response, collect IDs, ingest one movie, or eventually ingest a full batch. The other files should provide the individual pieces of that workflow.

## What each current file does

### `backend/data_ingestion/clients/tmdb_client.py`

This is the current TMDB connection and catalog request helper. It:

- loads `TMDB_BEARER_TOKEN` from `.env`;
- builds an authorization header;
- requests one `/movie/popular` catalog page when `get_movie_catalog_page()` is called;
- prints that request's HTTP status and returns its JSON response.

The commented URLs show the two request types needed later:

- `/movie/popular` for discovery;
- `/movie/{movieID}/credits` or the current `append_to_response=credits` approach for credits.

`run.py` controls when the catalog request begins by calling the ID-collection function.

### `backend/data_ingestion/movies/pydantic_models.py`

This contains the current Pydantic data shapes:

- `MovieId` for extracting one TMDB ID from a catalog result;
- `Genre`, `ProductionCompany`, and `SpokenLanguages` for nested metadata;
- `MovieInfo.origin_country` as a list of ISO country-code strings (no nested country model is needed);
- `MovieInfo` for core movie fields and metadata lists;
- `CastMember`, `CrewMember`, and `MovieCredits` for credits data.

The next model milestone is a single master movie-payload model that represents the complete TMDB detail response, including `MovieInfo` and `MovieCredits`.

### `backend/data_ingestion/movies/get_ids.py`

This is the Phase 1 discovery draft. `pull_movie_ids()` loops through TMDB result pages and appends each result's ID to a list.

It imports the TMDB catalog-page helper and `MovieId`, then returns the IDs to `run.py`. `run.py` starts the collection attempt.

### `backend/data_ingestion/movies/queries.py`

This currently connects to MySQL, runs `SELECT * FROM Movies`, and prints the results. It verifies that the database connection and `Movies` table can be reached.

Later, this area will grow to perform the normalized database write process: create or reuse lookup rows, insert/update the movie row using `tmdb_id`, create junction-table rows, and commit the transaction.

### `backend/data_ingestion/movies/run.py`

This is intended to be the main entry point for movie ingestion. Its job is to choose and order the steps, not to contain all detailed API or SQL code.

For example, it will eventually coordinate:

```text
choose discovery pages
→ collect IDs
→ fetch details for each ID
→ validate each response
→ save each movie and its related entities
```

## Current progress

| Area | Status | Notes |
| --- | --- | --- |
| TMDB authentication | Started | Bearer token is loaded from `.env`. |
| Catalog discovery request | Started | `tmdb_client.py` requests one popular-movie page when called. |
| Pydantic sub-models | Started | Models for IDs, movie metadata, cast, and crew exist. |
| Catalog ID collection | Started | `get_ids.py` loops through pages and returns TMDB IDs. |
| MySQL connection | Started | `backend/database/connection.py` creates a MySQL connector connection. |
| Reading the `Movies` table | Working as an experiment | `queries.py` prints current rows. |
| Inserting normalized movie data | Not started | The next database milestone. |
| Full movie pipeline | In progress | `run.py` collects IDs; detail ingestion and database insertion are next. |

## Recommended next steps

1. Add a TMDB detail-request function for `/movie/{tmdb_id}?append_to_response=credits`.
2. Create a master Pydantic model for the complete movie detail response with credits.
3. Add database insert/upsert functions for movies, lookup tables, and junction tables.
4. Have `run.py` loop from collected IDs through detail validation and database insertion.

## Next session: ingestion by table

Current status and full repeatable instructions: [ingestion todo](TODO.md).
Five base/junction pairs remain: origin countries, languages, actors, directors,
and writers. Movies, genres, and production companies use helper functions
sharing one transaction per movie; existing-movie repair is still unfinished.

For every section below, check pending/shared caches first, then query the
database on a cache miss before inserting. Always ensure the junction row
exists, including for cached entities; deduplicate input and handle existing
pairs. Publish pending cache entries only after the movie transaction commits.
Preload small lookup tables; resolve larger company/person tables on demand.
These are target implementation steps, not a claim that they are all complete.

### Shared setup

1. Use `tmdb_id` in movie SQL to match the schema (replace `tmbd_id`). Create the engine only once.
2. Before the movie loop, filter existing movie IDs and warm the genre, country, and language caches using the same connection.
3. Add a unique, non-null `tmdb_person_id` column to `Actors`, `Directors`, and `Writers`; add the API person `id` to `CastMember` and `CrewMember`. People cannot be reliably matched by name.
4. Fetch and validate movie details and credits before writing. Adjust the credit models to match the payload; do not require crew-only fields such as `job` on cast members.
5. Use one `engine.begin()` transaction per movie for its row and all relationships. Keep newly resolved IDs in pending dictionaries for reuse within that transaction; merge them into shared caches only after a successful commit.
6. Keep unique constraints and handle duplicate-key conflicts. Deduplicate relationship pairs before inserting, especially when a person has multiple crew jobs.

### Movies (existing sample)

1. Deduplicate incoming TMDB IDs; query existing matches in batches and filter them from the work list.
2. Only skip existing movies known to be fully ingested; repair any earlier partial records.
3. For each remaining ID, fetch details, validate with `MovieInfo`, and assign movie fields to variables.
4. Insert into `Movies` and capture `movie_autoinc_id` for every junction insert below. No separate movie cache is needed for the deduplicated, filtered list.
5. Commit after all of the movie's relationships are saved.

### Genres + MovieGenres (existing sample)

1. Warm `genre_cache` before the movie loop: genre name → `genre_id`.
2. Loop over `MovieInfo.genres` and assign the genre name to a variable.
3. Check the shared/pending genre cache; on a hit, reuse its ID.
4. On a miss, insert into `Genres`, capture `lastrowid`, and remember the pending ID.
5. In either case, insert into `MovieGenres` using `movie_autoinc_id` and the genre ID.
6. Update the shared cache after the movie transaction commits.

### Countries + MovieOriginCountries

1. Warm `country_cache` before the movie loop: country code → `country_id`.
2. Loop over `MovieInfo.origin_country`; each item is a code such as `US`, not an object with a name.
3. Check the shared/pending country cache; on a hit, reuse its ID.
4. On a miss, resolve the code's name from country lookup data, insert both `country_code` and `name` into `Countries`, capture `lastrowid`, and remember the pending ID.
5. In either case, insert into `MovieOriginCountries` using `movie_autoinc_id` and the country ID.
6. Update the shared cache after the movie transaction commits.

### ProductionCompanies + MovieProductionCompanies

Insertion is implemented: `MovieInfo.production_companies` is resolved by unique `tmdb_company_id`, with local IDs linked through `MovieProductionCompanies`. It preloads a company cache, queries on a miss, inserts if absent, deduplicates company IDs per movie, and checks existing links. `ingestion()` calls `insert_movie`, `insert_genres`, and `insert_companies` with the same connection inside one transaction per movie. Helpers update working cache copies; shared caches update only after that transaction commits. A company's `origin_country` is separate from the movie's origin countries. A company logo can be null. Seven isolated SQLite tests cover the logic and movie-wide rollback; live MySQL ingestion remains unverified. The current lookup-then-insert approach assumes a single writer; concurrent conflicts need additional handling if parallel ingestion is introduced.

The one-time test-database migration is `backend/database/migrations/20261101_origin_countries_and_production_companies.sql`. It requires empty country tables and does not backfill existing movies. Production countries are no longer part of the ingestion model.

### Languages + MovieLanguages

1. Warm `language_cache` before the movie loop: language name → `language_id`.
2. Loop over `MovieInfo.spoken_languages`; use `language.name` consistently for the variable, cache key, and stored name.
3. Check the shared/pending language cache; on a hit, reuse its ID.
4. On a miss, insert into `Languages`, capture `lastrowid`, and remember the pending ID.
5. In either case, insert into `MovieLanguages` using `movie_autoinc_id` and the language ID.
6. Update the shared cache after the movie transaction commits.

### Actors + MovieActors

1. Initialize an empty actor cache before the movie loop: TMDB person ID → `actor_id` (cache-aside).
2. Loop over `MovieCredits.cast`; assign the person's ID, name, and popularity to variables.
3. Check the shared/pending actor cache; on a miss, query `Actors` by `tmdb_person_id` using the current movie connection.
4. Reuse the existing actor ID, or insert the missing actor and capture `lastrowid`; remember the resolved ID.
5. Insert into `MovieActors` using `movie_autoinc_id` and the actor ID, whether cached, retrieved, or newly inserted.
6. Update the shared cache after the movie transaction commits.

### Directors + MovieDirectors

1. Initialize an empty director cache before the movie loop: TMDB person ID → `director_id`.
2. Loop over `MovieCredits.crew`, selecting `job == "Director"`; assign the person's ID and name to variables.
3. Leave `birth_date` null unless separately retrieved and validated; the current crew model has no birth date.
4. Check the shared/pending cache; on a miss, query `Directors` by `tmdb_person_id`.
5. Reuse the existing ID, or insert the director and capture `lastrowid`; remember the resolved ID.
6. Insert into `MovieDirectors` using `movie_autoinc_id` and the director ID.
7. Update the shared cache after the movie transaction commits.

### Writers + MovieWriters

1. Initialize an empty writer cache before the movie loop: TMDB person ID → `writer_id`.
2. Loop over `MovieCredits.crew`, selecting `department == "Writing"`; assign the person's ID and name to variables. Include each person once per movie, even with multiple writing jobs.
3. Leave `birth_date` null unless separately retrieved and validated.
4. Check the shared/pending cache; on a miss, query `Writers` by `tmdb_person_id`.
5. Reuse the existing ID, or insert the writer and capture `lastrowid`; remember the resolved ID.
6. Insert into `MovieWriters` using `movie_autoinc_id` and the writer ID.
7. Update the shared cache after the movie transaction commits.

## Running and extending ingestion benchmarks

From the project root, run:

```powershell
python -m backend.data_ingestion.movies.run
```

The `-m` option runs the file as a Python module so project imports resolve correctly. This command fetches movie IDs, pulls movie details, and performs actual database inserts. MySQL must be running, the required tables must exist, and the API and database credentials must be configured. The current ingestion code also reads `DATABASE_NAME` from `.env` for both preloading and insertion.

### What gets measured

`backend/data_ingestion/benchmarking/runtime.py` contains the reusable `timer()` and the separate `save_attempt()` JSON writer. The benchmarking `__init__.py` is empty. `movies/run.py` wraps the complete pipeline in a total timer and saves the attempt afterward.

| Measurement | Includes |
| --- | --- |
| `total_seconds` | ID fetching and ingestion, including setup; excludes writing the benchmark JSON. |
| `get_ids` | Fetching catalog pages and collecting movie IDs. |
| `preload` | Deduplicating IDs, reading existing movie IDs and genres, and filtering movies already stored. |
| `get_movies` | Fetching movie details and validating them with `MovieInfo`. |
| `insert_movies` | Preparing movie fields and inserting into `Movies`; final shared commit is measured by the pipeline total. |
| `insert_genres_and_movie_genres` | Resolving genres and inserting into `Genres` and `MovieGenres`; excludes final shared commit. |
| `insert_production_companies_and_movie_production_companies` | Resolving companies and writing company/movie links; excludes final shared commit. |

Timers inside the movie loop accumulate seconds across all movies. After the helper refactor, individual insert-stage timers measure each helper and exclude the shared transaction's final commit; the overall pipeline timer includes that commit. Total runtime also includes work outside individual stage timers, so the stage measurements need not add up exactly to the total.

### Saved attempts and failures

Results are saved to `backend/data_ingestion/benchmarking/runs.json`, created on the first run. The existing `runs.jsonl` file is not used. The JSON file contains an array of attempts; for example:

```json
[
    {
        "attempt": 1,
        "total_seconds": 12.5,
        "stages": {
            "get_ids": 0.5,
            "preload": 0.3,
            "get_movies": 9.5,
            "insert_movies": 1.0,
            "insert_genres_and_movie_genres": 1.0
        },
        "status": "success"
    }
]
```

Each run preserves earlier records and uses the highest saved attempt number plus one. If a Python exception interrupts ingestion, timers still record elapsed time and the entry point saves the attempt with `"status": "failed"` before letting the exception propagate. Stages that never started are absent. Saving requires a writable history file; forcibly terminating the process can prevent saving.

### Adding timing for more tables

Import the timer where it is needed:

```python
from backend.data_ingestion.benchmarking.runtime import timer
```

Wrap new work using the same `stages` dictionary already passed into ingestion:

```python
with timer("insert_countries_and_movie_origin_countries", stages):
    # Add your Countries and MovieOriginCountries insertion code here.
    ...

with timer("insert_languages_and_movie_languages", stages):
    # Add your Languages and MovieLanguages insertion code here.
    ...
```

Use separate names when you want separate measurements for preloading, API requests, or table inserts. Reusing a name adds elapsed time to its existing value. If you extract work into helper functions, pass the same dictionary along:

```python
def insert_actors(cast_members, stages):
    with timer("insert_actors_and_movie_actors", stages):
        # Add your Actors and MovieActors insertion code here.
        ...

# Inside ingestion, after credits have been fetched and validated:
insert_actors(credits.cast, stages)
```

New stage names are saved automatically; no changes to `save_attempt()` are needed. Work called inside the existing total timer is automatically included in total runtime. Keep stage names, measured boundaries, and batch sizes consistent when comparing runs. Existing-movie filtering can make later runs faster because there is less work to perform.

### How benchmarking works

The code has three responsibilities: `main()` runs the pipeline, `timer()` measures sections, and `save_attempt()` writes the results. Timing wraps the existing ingestion code; the statements inside each timed block still run normally.

**`main()` in `movies/run.py`** creates two empty dictionaries: `stages` for individual measurements and `total` for overall runtime. It starts with `status = "failed"`, wraps ID fetching and ingestion in the total timer, and sets the status to `"success"` only after the pipeline finishes. Passing `stages` into ingestion shares the same dictionary, so its timers update the results that `main()` later saves. The bottom-of-file check `if __name__ == "__main__": main()` starts the pipeline when the module is run, rather than when it is imported.

**`timer()` in `benchmarking/runtime.py`** is used like this:

```python
with timer("get_movies", stages):
    standard_result = get_specific_movie(movie_id, 0)
    unpacked_standard_result = MovieInfo(**standard_result)
```

The indentation defines which work is measured. `@contextmanager` is a decorator that makes the function usable with `with`. On entering the block, `perf_counter()` records a starting clock reading. `yield` pauses the timer function while the indented code executes. On leaving the block, the timer resumes and its `finally` block calculates elapsed seconds by subtracting the starting reading from the current reading. This also happens if the block raises an exception.

The dictionary update is equivalent to:

```python
elapsed = perf_counter() - started
previous_seconds = measurements.get(name, 0.0)
measurements[name] = previous_seconds + elapsed
```

`.get(name, 0.0)` returns the previous measurement, or zero if the name is new. Assigning the sum updates that entry. Repeated uses of the same name therefore accumulate time across movies.

**`save_attempt()` in `benchmarking/runtime.py`** handles storage separately. It reads existing JSON with `json.loads()`, or starts with an empty list if the file does not exist. It builds a record using the highest saved attempt number plus one, the total duration, a copy of `stages`, and the status. `append()` adds the record to the history list. `json.dumps(..., indent=4)` converts that list into readable JSON, which is written to a temporary file before replacing `runs.json`. Earlier records remain in the list.

`main()` calls the writer in a `finally` block, which runs after success or an exception. If ingestion raises an exception, the active stage timer records its time, then the total timer records its time, and finally the failed attempt is saved. The exception still propagates so Python displays the error. A success status means no exception escaped the pipeline; errors caught and hidden inside helper functions do not automatically mark it failed.

The output path uses `Path(__file__).resolve().parents[1]` to find the `data_ingestion` directory from `run.py`, then joins `"benchmarking"` and `"runs.json"` using `/`. For `Path` objects, `/` joins folders and filenames, so the output location does not depend on the terminal's current directory.

## Environment variables

The project currently expects these values in `.env`:

```env
TMDB_BEARER_TOKEN=your_tmdb_bearer_token
TRACKER_DB_HOST=localhost
TRACKER_DB_USER=root
TRACKER_DB_PASSWORD=your_password
TRACKER_DB_NAME=your_database_name
```
## Future Work
1. Establish a test database to run the code and confirm success
2. Account for duplicate insertions for genres, movies, etc
3. Add reusable caches for `Genres`, `Countries`, `Languages`, `Actors`, `Directors`, and `Writers` outside the movie loop. Each cache maps an identifying value to the table's local ID. Genre and language names can match the current unique-name columns; countries use country_code; people need a stable identifier such as a TMDB person ID stored in the database, because different people can share a name. On a cache hit, reuse the local ID; on a miss, check the database and insert only if the record does not already exist. Cache newly inserted records after a successful commit. Whether cached or not, ensure the current movie has the corresponding relationship in `MovieGenres`, `MovieOriginCountries`, `MovieLanguages`, `MovieActors`, `MovieDirectors`, or `MovieWriters` without duplicating an existing relationship. An empty cache does not mean the database is empty. Keep movie duplicate checks keyed by `tmdb_id`; avoid loading an entire growing movie or people catalog into memory without considering cache size.

4. measure the total pipeline runtime and the runtime of each major stage.
