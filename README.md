# Cross-Category Rating & Recommendation Platform

This project is a rating and recommendation web platform. It starts with a movie catalog from TMDB and is intended to grow to other categories, such as TV shows, video games, and books.

The movie ingestion work is currently the active part of the project. Its goal is to collect movie IDs from TMDB, request full details for each movie, validate the data, and store it in MySQL.

## Current movie ingestion hierarchy

```text
RecommendationReviewWebsite/
├── api/
│   └── tmdb_client.py
│       TMDB environment setup and catalog-page request helper.
│
├── database/
│   └── connection.py
│       Creates a connection to the MySQL database.
│
├── data_ingestion/
│   └── movies/
│       ├── run.py
│       │   The movie-ingestion command center. It will decide which steps run.
│       ├── ids.py
│       │   Phase 1: collect movie TMDB IDs from catalog/list endpoints.
│       ├── pydantic_models.py
│       │   Pydantic models for the TMDB movie payload and credits data.
│       └── queries.py
│           Current MySQL movie query functions; later this will contain insert/upsert work.
│
└── frontend.py
    Current frontend entry point.
```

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

### `api/tmdb_client.py`

This is the current TMDB connection and catalog request helper. It:

- loads `TMDB_BEARER_TOKEN` from `.env`;
- builds an authorization header;
- requests one `/movie/popular` catalog page when `get_movie_catalog_page()` is called;
- prints that request's HTTP status and returns its JSON response.

The commented URLs show the two request types needed later:

- `/movie/popular` for discovery;
- `/movie/{movieID}/credits` or the current `append_to_response=credits` approach for credits.

`run.py` controls when the catalog request begins by calling the ID-collection function.

### `data_ingestion/movies/pydantic_models.py`

This contains the current Pydantic data shapes:

- `MovieId` for extracting one TMDB ID from a catalog result;
- `Genre`, `ProductionCountry`, and `SpokenLanguages` for nested metadata;
- `MovieInfo` for core movie fields and metadata lists;
- `CastMember`, `CrewMember`, and `MovieCredits` for credits data.

The next model milestone is a single master movie-payload model that represents the complete TMDB detail response, including `MovieInfo` and `MovieCredits`.

### `data_ingestion/movies/ids.py`

This is the Phase 1 discovery draft. `pull_movie_ids()` loops through TMDB result pages and appends each result's ID to a list.

It imports the TMDB catalog-page helper and `MovieId`, then returns the IDs to `run.py`. `run.py` starts the collection attempt.

### `data_ingestion/movies/queries.py`

This currently connects to MySQL, runs `SELECT * FROM Movies`, and prints the results. It verifies that the database connection and `Movies` table can be reached.

Later, this area will grow to perform the normalized database write process: create or reuse lookup rows, insert/update the movie row using `tmdb_id`, create junction-table rows, and commit the transaction.

### `data_ingestion/movies/run.py`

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
| Catalog ID collection | Started | `ids.py` loops through pages and returns TMDB IDs. |
| MySQL connection | Started | `database/connection.py` creates a MySQL connector connection. |
| Reading the `Movies` table | Working as an experiment | `queries.py` prints current rows. |
| Inserting normalized movie data | Not started | The next database milestone. |
| Full movie pipeline | In progress | `run.py` collects IDs; detail ingestion and database insertion are next. |

## Recommended next steps

1. Add a TMDB detail-request function for `/movie/{tmdb_id}?append_to_response=credits`.
2. Create a master Pydantic model for the complete movie detail response with credits.
3. Add database insert/upsert functions for movies, lookup tables, and junction tables.
4. Have `run.py` loop from collected IDs through detail validation and database insertion.

## Environment variables

The project currently expects these values in `.env`:

```env
TMDB_BEARER_TOKEN=your_tmdb_bearer_token
TRACKER_DB_HOST=localhost
TRACKER_DB_USER=root
TRACKER_DB_PASSWORD=your_password
TRACKER_DB_NAME=your_database_name
```
