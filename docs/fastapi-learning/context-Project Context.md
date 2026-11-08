# RR — Project Context

Updated: 2026-11-01. Entry point: [[Projects/RR/Start Here|Start Here]].

## Goals and scope

**Confirmed by the user in this chat:** Understand the benchmarking process in depth. The user says this is the only part of their code they did not write and has started studying `contextmanager`, `try`, `finally`, and `yield`. Notes should follow existing vault examples. Use Obsidian to preserve project context and scope between chats.

**Documented product direction:** A cross-category rating and recommendation platform, beginning with movies. The repository README names TV, games, and books as possible later categories. [[Projects/An app that you can use to rate music]] records earlier ideas about sharing recommendations, rating profiles, music suggestions, and extending categories. These are planning sources, not evidence that those features exist.

**Current implementation focus:** TMDB movie discovery → Pydantic validation → normalized MySQL ingestion, with stage timings and JSON attempt history. Immediate authorized work in this chat is documentation and project context; no benchmark redesign or live ingestion is required.

## Verified from source on 2026-10-28

Repository: `C:\Projects\RecommendationReviewWebsite`.

| Area | Current evidence |
|---|---|
| Discovery | `backend/data_ingestion/movies/get_ids.py` requests popular-movie pages 1–29, skips unsuccessful page results, validates IDs, and collects them. |
| API | `backend/data_ingestion/clients/tmdb_client.py` supports catalog, movie details, and separate credits requests. Token is loaded from the environment; missing token raises during import. |
| Validation | `pydantic_models.py` contains movie metadata and credits models. Model existence does not mean its data is ingested. |
| Ingestion | `ingestion_process.py` deduplicates IDs, filters existing Movies rows, preloads genres, and inserts Movies, Genres, and MovieGenres. |
| Relationships | Country/language fields are modeled; country/language and cast/crew insert loops are not implemented in the inspected ingestion function. |
| Transactions | Movie insertion and genre operations use separate `engine.begin()` scopes; a whole movie and all relationships are not currently one transaction. |
| Benchmark | `runtime.py` accumulates elapsed seconds and saves JSON history. `run.py` measures the total and records success/failure in `finally`. |
| Frontend | `frontend.py` is a database-query experiment; the inspected file does not establish an implemented React interface. |

SQLAlchemy is currently used with explicit SQL through `text()` and engine connections. [[Rating & Recommendation/1. Software hierarchy]] describes a planned React/FastAPI/ORM architecture; it should not be read as the present implementation.

## Existing context and documentation drift

- [[Rating & Recommendation/0.1 Git Process]] — learning reference for Git workflow.
- [[Rating & Recommendation/1. Software hierarchy]] — planned application layers.
- [[Rating & Recommendation/2. Schema Planner]] — planned users, movies, ratings, recommendations, lookup tables, and junctions; deployed schema has not been verified in this chat.
- [[Rating & Recommendation/3. Workflow]] — early build sequence.
- [[Projects/Portfolio Plan]] — positions RR as a full-stack/backend portfolio project.
- [[Getting a Job/Projects/RR site]] — read during this update; currently contains no substantive text.

The README describes `ids.py` and says normalized insertion is not started, while source now has `get_ids.py` and movie/genre writes. Its later “Next session: ingestion by table” section is useful guidance, but proposed transaction and relationship work is not all implemented. Prefer inspected code for behavior; preserve the distinction between plan and completion.

## Constraints and working preferences

- **User-confirmed:** Explain concepts in depth using existing notes as a style reference; start with the Python control flow underlying the benchmark.
- **Observed note style:** Colored subsection titles, small code examples, syntax breakdowns, execution traces, and links to related concepts.
- **Documentation decision for this chat:** Learning material stays under `Data Engineering/Benchmarking`; durable project context lives under `Projects/RR`.
- **Scope:** Preserve source code and existing benchmark history while documenting. No API/database run was performed to produce these notes.
- **Secrets:** Record required variable names only (`TMDB_BEARER_TOKEN`, `TRACKER_DB_PASSWORD`, `DATABASE_NAME`); do not copy credentials into notes.

## Assumptions and limits

- RR is treated as the Recommendation & Review repository identified above, supported by the repository and vault note names.
- Movies are treated as the current priority based on code and README; the user has not selected a deadline, deployment target, or final MVP feature set in this chat.
- Historical benchmark results do not establish today's database contents or current end-to-end correctness.
- No previous chats were available here. This context uses the visible conversation, existing notes, and inspected source only.

Continue with [[Projects/RR/Decisions and Open Questions]] and [[Projects/RR/Next Steps]].

## User-supplied data references — 2026-11-01

- [[Projects/RR/Movie Detail Response]] preserves the supplied single-movie JSON and maps its fields to the schema. It is a detail object, not a discovery page with a results list, and contains no cast/crew data.
- [[Projects/RR/Database Schema]] preserves all 17 supplied CREATE TABLE definitions. This is the user-confirmed schema reference, superseding the earlier planner where they differ; live database deployment has not been checked.
- Preserve the distinction between local movie_id and external tmdb_id. The supplied people tables have no tmdb_person_id; adding one is still proposed work.
- The code observations above remain dated 2026-10-28; this context update does not reconfirm current source behavior or execute ingestion.

## Country/company scope decision — 2026-11-01

User chose movie origin countries and production companies instead of storing production countries: no current product use was identified for production-country relationships. The Pydantic model and local rr_database_test schema have been updated; see the applied-change sections in [[Projects/RR/Database Schema]] and [[Projects/RR/Movie Detail Response]]. This supersedes the earlier statement that live deployment was unverified for these tables. Existing movies were preserved, and country/company ingestion and backfill remain unfinished. The incomplete country loop now iterates origin_country string codes with an explicit placeholder; no automatic API/database ingestion was run.

## Ingestion continuation and context preference — 2026-11-01

User requested an explicit remaining-table checklist and corrected reusable instructions, not implementation of those remaining sections in this turn. See [[Projects/RR/Ingestion Plan]] and [[Projects/RR/Next Steps]]. Current source confirms six unfinished pairs: origin countries, production companies, languages, actors, directors, writers. Movies/genres have insertion code, but per-movie transaction atomicity and repair/backfill remain unfinished. People models/schema still require stable external IDs before reliable identity matching.

Reason for correcting the recipe: a cache miss is not proof of database absence, cached entities still need movie junction rows, and publishing cache entries before a transaction commits can leave IDs for rolled-back rows. Preload small tables; resolve larger tables on demand.

Standing user preference: maintain context and todo after major changes and when wrapping up a session/day without requiring a reminder. Stored in repository AGENTS.md as well as Start Here. No scheduled automation was requested or created.

## Production companies first — 2026-11-01

User is starting production companies before countries. Their section 4.3 company heading still had the prior country loop underneath. Interpreted the request to update country cache/code as switching that scaffold to production companies; a clarification was offered but no answer arrived before this scoped setup change. Replaced country cache/preload with production_companies_cache keyed by tmdb_company_id, looping over MovieInfo.production_companies. Corrected the timer label and retained an explicit pass so the user can implement company insertion. Company records and junctions are NOT written yet; countries are deferred, not complete. Preloading companies follows the existing small learning-project structure; on-demand resolution remains the scalable alternative. Syntax and diff checks passed; no live ingestion or database changes were made in this step.

## Country model cleanup — 2026-11-01

Removed the unused Country class and its AliasChoices/Field imports. MovieInfo.origin_country remains list[str], matching the supplied JSON ["US"]. Genres, production companies, and spoken languages remain nested models because their JSON items are objects. The database country_code column receives a code string; country-name resolution is still unimplemented. Earlier suggestions to add a country lookup model or alias were unnecessary for the current ingestion and are superseded by this correction. Supplied JSON validation passes; no database changes were needed. The user's production-company insertion is still being written; its unfinished loop currently prevents parsing ingestion_process.py, and was left untouched in this focused model cleanup.

## Production-company code review and fixes — 2026-11-01

User wrote the company section and requested verification. Corrected undefined company_cache/movie_autoint_id variables, inconsistent TMDB ID spelling, SQL column origin_country spelling, mismatched column/value order, missing closing parentheses, indentation, and referencing a cache entry before setting it. Kept the user's cache-hit/cache-miss structure and existing movie/genre sections. Company IDs are deduplicated per movie; cache misses query by tmdb_company_id before insert; both branches ensure the local-ID junction exists. Company+link share a transaction and cache IDs are published only after commit.

Five tests in tests/test_company_ingestion.py exercise real ingestion against isolated SQLite with mocked TMDB responses: new/reused companies, duplicate inputs and distinct IDs sharing a name, preloaded local IDs, a company appearing after preload, empty companies, and rollback on junction failure. They pass. No live MySQL run or schema change was made during this review. Current single-writer lookup/insert logic can still race under concurrent writers. Whole-movie atomicity remains unfinished: earlier movie/genre transactions can remain committed after a later company failure. Existing movie filtering still prevents backfilling new relationships automatically.

Five unimplemented pairs remain: origin countries, languages, actors, directors, writers. Source, README, repository TODO, and vault continuation notes now distinguish implemented company logic from remaining MySQL verification and recovery work.

## Session wrap-up — 2026-11-01

The user is done for the session and plans to refactor existing movie/genre/company sections into functions next time, BEFORE completing remaining tables. Keep ingestion() as coordinator. Use one outer engine.begin() per movie and pass conn to each helper. Parameters include local movie_id for junctions, the relevant current-movie list (e.g. unpacked_standard_result.genres), and the table cache. Cache updates must wait for the outer transaction commit, not merely helper completion. The refactor has NOT been implemented.

User understands company cache keys, nested model vs string-list payloads, and connection vs engine. Genre review found its current single-writer/new-movie flow sound, with duplicate-payload and partial-commit limitations; no genre changes were requested. Company code gained fixes and additional defensive behavior earlier; user objected to unexplained edits. Standing preference: explain review findings first and obtain an explicit edit instruction before fixing or adding behavior. Stored in AGENTS.md as well.

At wrap-up inspection the company cache assignment ends with company_autoinc_idi rather than company_autoinc_id. Do not silently fix it in this documentation turn; check/explain next session. The earlier five passing isolated tests predate this latest edit. No new ingestion or live database operation was run at wrap-up.

Next sequence: recheck current code, extract helpers gradually, implement shared transaction/cache safety, adapt tests, then countries, languages, actors/directors/writers. Existing-movie backfill, country names, credits-model/person-identity prerequisites, and live MySQL verification remain open. See [[Projects/RR/Next Steps]] and [[Projects/RR/Ingestion Plan]].

## Shared-connection helper refactor completed — 2026-11-02

Explicitly requested by the user: implement the helper design with minimal changes, preserve all existing comments, add necessary comments in their numbered/separator style, and explain the final changes. Extracted insert_movie(conn, movie_id, unpacked_standard_result), insert_genres(conn, movie_autoinc_id, genres, genre_cache), and insert_companies(conn, movie_autoinc_id, companies, production_companies_cache) in the same file. insert_movie's movie_id input is the external TMDB ID; its return value is the local database ID. Existing variable/SQL names and comments were retained; old transaction-related comments have adjacent clarifications.

The coordinator ingestion() retains setup/preload/filtering/fetch logic and uses one engine.begin() per movie. Helpers use its conn without starting transactions. Per-movie working dictionary copies keep new IDs out of shared caches until the outer commit. Corrected the company_autoinc_idi typo. Existing company deduplication/lookup/link checks and genre behavior were retained; no extra table features added. run.py/main(), models, and database schema were untouched.

Seven isolated SQLite tests pass: existing company cases, genre reuse across movies, company failure rolling back movie+genre+company writes, and later-movie failure preserving earlier commits. Tests mock API calls; no live MySQL ingestion was run. Shared-cache publication remains after the outer transaction context. Stage timer names are unchanged; their durations now exclude final shared commit, which remains included in pipeline total.

Next: origin-country helper and name lookup, then languages and people. Existing-movie backfill and live MySQL verification remain open. This supersedes earlier statements that the helper refactor or whole-movie transaction was not implemented.

## Full country reference added — 2026-11-02

User requested a separate full reference dictionary rather than manually writing the 25 codes in the current movie sample. Added backend/data_ingestion/movies/reference_names.py with country_names: all 251 country/territory entries returned by TMDB configuration/countries?language=en-US on this date, sorted by code and mapped to english_name. Includes countries outside the current sample. Importing the module is offline; it does not populate the database. Import and key/value format checks passed. Ingestion logic and database were unchanged. Next: use this mapping in the Countries + MovieOriginCountries helper; code-to-local-ID cache and writes remain unfinished. This supplies the previously unresolved country-name source; unknown future codes still need deliberate handling.

## Repeatable table instructions refreshed — 2026-11-02

User requested an updated lookup/junction recipe. Updated the instructional block in ingestion_process.py, repository TODO, and vault Ingestion Plan to follow the current helper architecture: shared cache setup/preload, consistent cache names, table helper parameters, working copy, same-conn timed helper call, key extraction, cached/new entity resolution, required reference fields, junction insert in both branches, working-cache additions, and shared update after outer commit. Country example distinguishes code-to-name reference from code-to-local-ID cache. Full preload/single-writer assumptions are stated; extra database lookup is conditional rather than presented as inherently required. No executable ingestion changes or database operations were made. Country implementation is in progress and remains unverified.

## Country setup fixes — 2026-11-02

User explicitly requested only the four minor errors identified in review be fixed. Corrected country_names import to backend.data_ingestion.movies.country_names; country preload now selects country_code and country_id; ingestion consistently copies/updates country_cache; helper call uses unpacked_standard_result. Preserved helper parameter countries_cache and unfinished pass body. Added Countries to the isolated test fixture because preloading now queries it. Seven tests pass; these do not establish country insertion completeness. No live database changes or ingestion run. Country writes/junction handling still need to be implemented by the user.

## Country insertion minor fixes — 2026-11-02

User wrote insert_countries and explicitly requested remaining small errors be fixed. Corrected country_autoint_id/country_cod to country_autoinc_id/country_code; assigned conn.execute result to country_result before lastrowid; added missing dictionary comma/closing parentheses and corrected parameter key country_code. Preserved the user's loop, branches, SQL and cache update structure; no deduplication or extra lookup behavior was added. Added MovieOriginCountries to the isolated test fixture and tests for multiple origins/reused countries across movies and unknown-code rollback. All nine tests pass. Unknown names still raise KeyError; duplicate origin entries can raise duplicate-key errors. No live database ingestion was run. Country pair is implemented/tested in isolation; four pairs remain: languages, actors, directors, writers. Next is Languages + MovieLanguages; backfill, real MySQL verification and people-model/schema prerequisites remain open.

## Combined reference dictionaries — 2026-11-02

User requested a full language mapping alongside countries and a fitting module name. Renamed country_names.py to reference_names.py in backend/data_ingestion/movies. It contains country_names (251 preserved country/territory entries) and language_names (all 187 entries returned by TMDB configuration/languages, code to english_name). Updated the ingestion country import; imports make no network calls. Both dictionaries validated and all nine isolated ingestion tests pass. No model/schema or database changes; language insertion is still unfinished and the current Languages schema still stores only name. Use language_names[language.iso_639_1] if an English reference name is wanted; do not assume a language-code database column was added.

## Spoken-language ingestion implemented — 2026-11-02

User explicitly requested the full spoken-language section, including helper/setup and timed call. Added insert_languages(conn, movie_autoinc_id, languages, language_cache), name-to-local-ID cache/preload, per-movie working_languages copy, insert_languages_and_movie_languages timer in the existing transaction, and shared-cache update after commit. The helper reuses/inserts Languages.name from language.name and inserts MovieLanguages using local IDs. No extra database lookups or deduplication were added; duplicate input can raise a junction uniqueness error as with countries/genres. The language reference dictionary is not needed because the nested model already supplies names. Models, schema, original_language and run.py/main() are unchanged. Twelve isolated SQLite tests pass, including multiple languages/reuse, preloaded IDs and whole-movie rollback on language-link failure. No live database ingestion was run. Three pairs remain: actors, directors, writers; fix credits models/person IDs before implementing them. Backfill and MySQL verification remain unfinished.

## Credits models corrected — 2026-11-02

User explicitly requested the identified model fixes. Verified actual TMDB movie 550 credits: cast supplies id/name/popularity and no department/job; crew supplies id/name/department/job. Added required person id to CastMember and CrewMember; removed cast department/job requirements and retained its existing valid known_for_department field. MovieCredits structure unchanged. Local nested-model validation and all twelve isolated ingestion tests pass. No database schema or people ingestion changes were made. Still add stable tmdb_person_id to people tables safely and fetch/validate credits in the pipeline before implementing Actors/MovieActors, Directors/MovieDirectors and Writers/MovieWriters.

## People ingestion implemented; user verifies MySQL batch — 2026-11-02

User explicitly delegated the remaining actor/director/writer implementation and isolated tests, then will verify the live MySQL batch personally. Added insert_actors, insert_directors and insert_writers using the existing shared-connection helper pattern and numbered comments. People caches are TMDB person ID -> local role-table ID, resolved on demand by database query rather than full preload. Per-movie working copies publish only after outer commit. Repeated person IDs are collapsed per movie/role; distinct IDs may share a name. Directors are crew with job == Director; writers are crew in department == Writing (all Writing jobs, including screenplay/story). People with multiple roles may appear once in each relevant role table. Cast popularity is stored; director/writer birth dates stay null without extra API calls.

Added get_credits timer and separate MovieCredits validation before the write transaction. Failed, malformed or movie-ID-mismatched credits stop before insertion. Added timed actor/director/writer calls inside the movie transaction. Existing movie filtering, other helpers, main(), models and discovery behavior are unchanged; existing movies are NOT backfilled.

Inspected local rr_database_test: Actors, Directors and Writers were empty. Applied backend/database/migrations/20261102_people_tmdb_ids.sql to add unique non-null tmdb_person_id columns; verified all three tables remain empty. This is a schema change only, not a live ingestion batch.

Seventeen isolated tests pass (SQLite with mocked API): full pipeline base cases, duplicate credits, writer/director role filtering, same-name/different-ID actors, cross-movie reuse, lookup of existing local people IDs, missing/mismatched/invalid credits, and whole-movie rollback when the final writer junction fails. Concurrency conflict retries and existing-movie completeness/backfill are still unfinished. No claim of verified live MySQL ingestion.

Created docs/MYSQL_BATCH_CHECK.md with a bounded explicit-ID ingestion command and read-only people join queries. User must choose new IDs: the current 579-era movie catalog may already contain common sample IDs, and ingestion skips any existing movie. All planned table-pair sections are implemented; next is the user's MySQL batch and review, then application-phase scope.

## API request retry implementation — 2026-11-04

User learned the timeout/retry/session flow and explicitly requested retry implementation while preserving their timeouts. Verified existing (5, 20) timeouts and Timeout handlers. Added create_api_session in backend/data_ingestion/clients/tmdb_client.py: Retry(total=2, connect/read/status=2, other=0, allowed_methods={GET}, status_forcelist=429/500/502/503/504, backoff_factor=1, respect_retry_after_header=True, raise_on_status=False), HTTPAdapter, and HTTPS mount. Catalog/details/credits helpers each open/close their configured session with with, retaining existing signatures and exception policies. Sessions are not shared across different helper calls; this deliberately keeps caller code unchanged. Final HTTP error messages now report status instead of always blaming credentials.

Twenty-four isolated tests pass: 17 ingestion tests plus 7 retry/cleanup tests using actual Requests/urllib3 retry machinery with mocked HTTP transport. Covered retrying 503, bounded status exhaustion, no retry for 401/404, 429 Retry-After waiting, connection/read failure recovery, timeout values and session closure. No real API requests or database ingestion were run in this turn.

Remaining limits: adapter retries do not restart body-read failures after response headers; exhausted connection/read retries can be wrapped as ConnectionError and reach the generic handler. Existing return-None handling is preserved: discovery can still skip failed pages after retries and report an incomplete batch as success. A stricter stop/partial-success policy is future work, not silently added. User's live MySQL batch verification and existing-movie backfill remain open unless separately confirmed.

## Backend hierarchy reorganized — 2026-11-04

User requested an organized backend separating FastAPI and ingestion, including all directory/import repairs. Chose one backend package: web_api for FastAPI, data_ingestion for batch ingestion, database for shared connection/migrations. Moved the former api/tmdb_client.py into backend/data_ingestion/clients/tmdb_client.py. Existing movies and benchmarking folders moved under backend/data_ingestion, with runs.json preserved. Connection/migrations moved under backend/database. Root frontend.py is still the legacy DB-read experiment; its formerly case-mismatched Database import now uses backend.database.connection.

Added package __init__.py files and backend/web_api/main.py containing only a FastAPI app instance and a starter comment. No movie endpoints implemented. Starting the web API does not import ingestion or require TMDB credentials. Added backend/requirements.txt, created local .venv, installed backend dependencies there, and ignored .venv in Git. Global Python was not modified. No application business/SQL logic or root .env location was changed.

Updated all Python/test imports, command examples, README hierarchy, TODO and project context paths. Run from the repository root:
- Web API: .\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --reload
- Ingestion: .\.venv\Scripts\python.exe -m backend.data_ingestion.movies.run
- TMDB preview: .\.venv\Scripts\python.exe -m backend.data_ingestion.clients.tmdb_client
- Tests: .\.venv\Scripts\python.exe -m unittest discover -s tests -v

All 24 isolated tests pass in the new environment. Verified moved modules import, run.main's benchmark save path resolves to backend/data_ingestion/benchmarking/runs.json, and prior history matches Git after normalizing CRLF. FastAPI /docs and /openapi.json respond in-process with no ingestion imports or TMDB token. Windows async loop needed execution outside sandbox for that smoke check. No live API/MySQL ingestion or database/schema changes occurred. Next is the user's first FastAPI route; MySQL batch verification/backfill and catalog failure policy remain open. Historical earlier paths in code notes are superseded by this section and current README.

## Implementation-led FastAPI learning — 2026-11-06

User wants to learn through implementation now, using concise reusable FastAPI references instead of continuing a sequential course. Preserve their colored numbered headings, definitions, small examples, syntax breakdowns and execution traces. Topics 4–18 were written under Software Development/FastAPI; existing Topics 1–3 were preserved. Notes are reference examples, not implemented application features.

Current inspected backend/web_api/main.py still contains only the application object; no application endpoints were added. Continue locally with MySQL, then React. Online portfolio hosting remains desirable at $0, but GitHub Pages/Render/Neon were discussed as options only; no provider or PostgreSQL migration was selected. Live MySQL batch verification, backfill and catalog failure policy remain unresolved; no database state was inspected in this documentation task.
