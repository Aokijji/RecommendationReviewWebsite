# RR ingestion todo

Updated 2026-11-04; schema migrations and ingestion implementation are recorded below.

## Refactor completed — 2026-11-02

- [x] Extract insert_movie, insert_genres, and insert_companies, preserving comments and existing SQL/lookup behavior.
- [x] Keep ingestion() as coordinator; run.py/main() is unchanged.
- [x] Share one outer engine.begin() connection/transaction per movie.
- [x] Pass current-movie data and local junction IDs to helpers; insert_movie returns lastrowid.
- [x] Use per-movie working cache copies; publish shared cache updates only after outer commit.
- [x] Correct company_autoinc_idi to company_autoinc_id.
- [x] Seven isolated SQLite tests pass, including all-table rollback and preservation of earlier committed movies.

Countries + MovieOriginCountries is implemented and tested in isolation. Spoken-language ingestion is also implemented. All planned table-pair sections are now implemented; next is the user-run controlled MySQL batch. Country-name mapping is available in movies/reference_names.py; existing-movie backfill and live MySQL
verification remain unfinished. Individual stage timers exclude the final
shared commit; the outer pipeline total includes it.

Review preference: explain findings first; the user wants to write/understand
the code. Ask before applying review fixes or adding optional defensive logic.

## TMDB request retries implemented — 2026-11-04

- [x] Retain existing (5, 20) connect/read timeouts and timeout handlers.
- [x] Add create_api_session: Retry policy -> HTTPAdapter -> HTTPS Session.
  At most two combined retries, GET only for read/status handling, with
  429/500/502/503/504 status retries, backoff and Retry-After support.
- [x] Catalog, detail and credits helpers use the configured session in a with
  block; each call owns/closes its session. No caller signatures changed.
- [x] Final HTTP errors report the actual status rather than always blaming
  the token. Other existing return/raise behavior is retained.
- [x] Twenty-four isolated tests pass, including real retry machinery with a
  mocked transport. No live API requests or database ingestion were run.
- [ ] Decide final catalog-failure policy: after retries, HTTP/network failures
  can still return None and discovery currently skips those pages.
- [ ] Adapter retries do not restart body-download failures after the response
  has begun. Exhausted connection/read retries may be wrapped as ConnectionError
  and reach the general handler. Documented, not changed into a new batch policy.

## Current state

- [x] Discover movie IDs, validate details, and measure stages/save attempt history.
- [x] Insert Movies and Genres + MovieGenres (implemented; share the movie transaction, backfill/recovery still need work).
- [x] Model movie origin-country codes and production companies.
- [x] Remove the unused Country model/alias: movie origin_country is list[str]; country-name lookup remains separate unfinished work.
- [x] Add Countries.country_code, rename MovieOriginCountries, and create company tables in rr_database_test.
- [x] Implement/review ProductionCompanies + MovieProductionCompanies; seven isolated tests pass after the shared-transaction refactor. Live MySQL ingestion has not been run.

## Remaining ingestion verification

All planned movie-catalog table pairs are implemented, including Actors/MovieActors,
Directors/MovieDirectors, and Writers/MovieWriters. No live ingestion batch was
run by the assistant. User will verify a small MySQL batch next; existing movies
are skipped, so select an unstored TMDB ID. See docs/MYSQL_BATCH_CHECK.md.

## Shared prerequisites and finishing work

- [x] Add the complete TMDB country-code/name reference in backend/data_ingestion/movies/reference_names.py (251 entries, fetched 2026-11-02). No manual list or request on import.
- [x] Insert/reuse countries using the country-name dictionary and link movies. Nine isolated tests pass, including multiple origins and cache reuse. An unknown code currently raises KeyError and rolls back the movie; duplicate origins are not deduplicated. No live MySQL ingestion was run.
- [x] Correct country reference import, preload columns, shared-cache name, and movie variable in helper call (2026-11-02). Cache setup is wired; insert_countries still contains only a placeholder, not database writes.
- [x] Fetch and validate separate MovieCredits before writing; missing, invalid or mismatched credits fail before insertion.
- [x] Add id to CastMember/CrewMember and remove department/job from CastMember; verified field shapes against actual TMDB credits (2026-11-02). Existing known_for_department retained. Database person-ID columns are not added yet.
- [x] Inspect verified-empty Actors/Directors/Writers and add unique non-null tmdb_person_id (migration 20261102_people_tmdb_ids.sql applied). No people rows inserted.
- [x] Refactor existing movie/genre/company writes to one transaction per movie and publish working caches after commit. Future table sections must use the same conn.
- [ ] Define completeness and repair/backfill: current new_movie_ids skips every existing movie. The 579 movies observed before migration will not automatically receive the new relationships.
- [ ] Reuse existing base rows and handle duplicate junction pairs on reruns; database uniqueness remains authoritative.
- [ ] Validate new entity, existing entity, duplicate input, existing movie repair, missing/empty optional metadata, and mid-movie failure/rollback.
- [ ] Handle API failures and actual payload null/empty fields intentionally; do not silently equate skipped discovery pages with complete ingestion.
- [ ] Add timers around each implemented pair and include commit in the intended measurement. The production-company timer now measures actual company/link transactions.
- [ ] Verify a controlled MySQL company ingestion. Single-writer lookup/insert logic is tested; concurrent runs can still race and require unique-conflict handling/retries if enabled.
- [ ] Finish documentation/status cleanup and benchmark comparable workloads after correctness checks.

## Repeatable steps for each table pair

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

## Outside catalog ingestion

Users, Ratings, Recommendations, and RecommendationRatings are application features, not TMDB import sections. Do not create user-generated data from movie API aggregates.

## Project context

Current work order: credits-model/person-identity prerequisites, then Actors + MovieActors. Existing sections are now helpers sharing one movie transaction; seven tests pass. Backfill and live MySQL verification remain unfinished. Preloading companies follows the current learning structure; switch to on-demand resolution if the table grows large.

Obsidian entry point: C:\Vault me copy\Vault me local\Projects\RR\Start Here.md.
Update the RR context after major changes and session wrap-ups without waiting for a reminder. Keep facts, proposals, and unfinished work distinct.

- Reference module renamed to backend/data_ingestion/movies/reference_names.py: country_names (251) and language_names (187), both full TMDB snapshots fetched 2026-11-02. Ingestion import updated. Language schema and ingestion remain unfinished; this change only adds the name reference.

## Spoken languages implemented — 2026-11-02

- [x] Add insert_languages, language-name cache/preload, per-movie working copy, timed call and post-commit cache update. Uses MovieInfo.spoken_languages and language.name to match the existing schema; original_language is unchanged.
- [x] Twelve isolated tests pass, including multiple languages, preloaded local IDs and full rollback on language-junction failure. No live MySQL ingestion/schema change.
- [ ] Remaining pairs: Actors + MovieActors, Directors + MovieDirectors, Writers + MovieWriters. Credits/model identity prerequisites and backfill remain open. Duplicate spoken-language entries are not deduplicated, consistent with the existing country/genre pattern.

## People sections implemented — 2026-11-02

- [x] insert_actors, insert_directors and insert_writers with numbered comments,
  TMDB-person-ID caches resolved on demand, per-movie working copies, timers,
  and shared transaction/commit-safe cache updates.
- [x] Deduplicate by person per role/movie; allow distinct IDs sharing a name.
  Directors use job == Director; writers use department == Writing (includes
  screenplay/story and other Writing credits). Birth dates remain null.
- [x] Seventeen isolated tests pass, including role filtering, local-ID reuse,
  invalid/missing credits, and whole-movie rollback at the writer junction.
- [ ] User-run MySQL batch verification; assistant has not run live ingestion.
- [ ] Backfill existing movies' missing relationships; current pipeline skips
  existing movie IDs. No completeness/backfill feature was added in this task.

Current next step supersedes older checklist fragments above: verify a small
new-movie batch, review the people implementation, then choose the next app phase.

## Backend hierarchy reorganized — 2026-11-04

- [x] Group FastAPI (backend/web_api), ingestion (backend/data_ingestion), and
  shared database connection/migrations (backend/database) under backend.
- [x] Move TMDB client into backend/data_ingestion/clients; update all Python
  imports, test imports, run commands, and documented paths. Root frontend.py
  remains a legacy database-read experiment with its connection import fixed.
- [x] Add package __init__.py files and minimal backend/web_api/main.py with
  app = FastAPI(...); no application routes or database startup side effects.
- [x] Add backend/requirements.txt and install into ignored local .venv.
- [x] All 24 tests pass in .venv; moved modules and benchmark path verified.
  Existing runs.json contents preserved. FastAPI docs/OpenAPI work in-process
  without ingestion imports, TMDB credentials, API calls or database access.
- [ ] User next: learn/add the first FastAPI route in backend/web_api/main.py.
  Run from root: .\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --reload
- [ ] Controlled MySQL batch verification/backfill and catalog completeness
  policy remain unresolved; folder movement does not complete them.

## Implementation-led API learning — 2026-11-06

- [x] Prepare concise FastAPI reference notes for Topics 4–18; preserve the
  user's existing Topics 1–3 and keep general notes separate from RR context.
- [ ] Implement the first route with the user, then movie list/detail routes;
  use notes as needed instead of requiring a sequential course first.
- [ ] Continue API then React locally with MySQL. Free online hosting remains
  a later option; no provider or PostgreSQL migration has been selected.
- [ ] Verify the live MySQL batch before assuming complete relationships.
  Existing-movie backfill, catalog failure policy and measured pipeline
  improvements remain unfinished. No API features were added by this notes task.

## Movie catalog preview — 2026-11-07

- [x] User wrote and confirmed a local HTTP 200 from `GET /health`.
- [x] User implemented a paginated `GET /movies` that selects the movie ID,
  title and poster path. Live MySQL endpoint verification is not recorded here.
- [x] Build the local design preview in React with Vite under
  `frontend-preview/`. The dark theme, poster and title cards, and 1, 2, 3
  and Next controls use sample data. The production build passed and the
  local dev server returned HTTP 200 for the page and React entry.
  Run `pnpm dev` from `frontend-preview/` and open the printed local URL.
- [ ] Review the preview with the user, then build React against the working
  API. The user writes FastAPI and Codex handles the React UI and interactions.

## Accounts and rating permissions — 2026-11-08

- [x] Add registration, login, logout, and `GET /me` with Argon2id password
  hashes and seven-day server-side sessions. Protected writes use the
  authenticated user ID and reject edits by a different rating owner.
- [x] All 24 existing tests passed. An isolated HTTP smoke check covered the
  account flow, session revocation and expiry, and rating ownership.
- [ ] Apply `backend/database/migrations/20261108_user_sessions.sql` to the
  configured MySQL database and verify the endpoints with that schema.
- [ ] Connect React forms and signed-in actions to the API. Before public
  launch, add login throttling, account recovery, and expired-session cleanup.

## Movie detail and live catalog

- [x] Register `GET /movies/{movie_id}`, return a single movie object, and
  return 404 for an unknown ID. Read-only HTTP checks against local MySQL
  passed for page 2, its first movie, and unknown and invalid IDs.
- [x] Connect the React catalog to FastAPI through Vite's local proxy. Movie
  cards link to detail pages, and Back to movies restores the catalog page.
  The production build and a proxy check with sample responses passed.
- [ ] Review the live catalog and detail layout in the browser. Account
  migration and React account forms are separate work.
