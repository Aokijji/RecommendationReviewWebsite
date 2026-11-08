# RR — Next Steps

Updated: 2026-11-02. [[Projects/RR/Start Here|Start Here]] · [[Projects/RR/Project Context|Project Context]].

## Current learning work

- [x] Read the existing RR planning notes and benchmark learning references.
- [x] Trace `runtime.py`, `run.py`, and timer placement in `ingestion_process.py`.
- [x] Write [[Data Engineering/Benchmarking/RR Benchmarking - Complete Walkthrough|the complete benchmark walkthrough]].
- [x] Create linked project context, decisions, open questions, and this continuation list.
- [ ] Read the walkthrough alongside the source and explain where execution is paused at `yield`.
- [ ] Trace both success and failure: inner timer → total timer → history writer → caller.
- [ ] Explain why repeated stage names accumulate and why missing stages differ from zero-duration stages.
- [ ] Compare attempts 5 and 6 and identify which conclusions require workload counts that are not currently saved.

## Current ingestion todo

Detailed checklist and repeatable table instructions: [[Projects/RR/Ingestion Plan]]. The matching repository checklist is TODO.md.

- [x] Switch models to origin_country codes and production companies; migrate the local test schema.
- [ ] Countries + MovieOriginCountries: deferred until after companies; restore country cache/preload, resolve names, insert/reuse and link.
- [x] ProductionCompanies + MovieProductionCompanies: implemented and reviewed; five isolated tests pass. Live MySQL ingestion is not yet verified; whole-movie transactions/backfill remain unfinished.
- [ ] Languages + MovieLanguages: implement preload/cache and base/junction writes.
- [ ] Actors + MovieActors: fix credits models, add stable person IDs, then insert/reuse and link.
- [ ] Directors + MovieDirectors: use crew director jobs and stable person IDs; leave unknown birth dates null.
- [ ] Writers + MovieWriters: confirm writing-role selection, deduplicate person IDs, insert/reuse and link.
- [ ] Refactor movie/genre commits into one transaction per movie; publish cache updates only after commit.
- [ ] Define repair/backfill for existing movies; current filtering skips their missing relationships.
- [ ] Verify duplicate handling, reruns, API/model errors and rollback before benchmarking.

Next concrete action: implement Countries + MovieOriginCountries as a helper using the shared conn and per-movie working cache pattern. Choose country-code/name lookup data first. The movie/genre/company refactor is complete.

## Context maintenance — user preference

Update existing RR context and todo after major changes and when the user signals a session/day wrap-up, without waiting for a reminder. Capture decisions and reasoning, verified implementation, constraints, open questions, and next actions; label assumptions. Keep Start Here short. This preference is also stored in the repository AGENTS.md so future chats can discover it. No unattended daily task was created.

## Session wrap-up — 2026-11-01; resume here

**User decision:** Refactor now, before finishing the remaining table sections. Keep ingestion() as the coordinator; helpers execute their section using the supplied connection and cache.

- [ ] Recheck current company code first: its final assignment now says company_autoinc_idi, apparently a typo. Prior passing tests predate this edit.
- [ ] Extract insert_movie, insert_genres, and insert_production_companies gradually, preserving understandable existing logic.
- [ ] Open one engine.begin() transaction per movie in ingestion(); pass its conn into every helper instead of passing engine and opening separate transactions.
- [ ] Pass the local movie ID for junction use, the current movie's relevant data list, and that table's cache. Example: insert_genres(conn, movie_autoinc_id, unpacked_standard_result.genres, genre_cache).
- [ ] Publish new cache IDs only after the outer transaction commits. Helpers may use pending maps or per-movie working copies; a later failure must not leave shared cache IDs for rolled-back records.
- [ ] Adapt/run tests, including a later-section failure rolling back the movie and every relationship.
- [ ] Then return to Countries + MovieOriginCountries, languages, actors, directors, writers. Backfill and country-name resolution are still open.

**Working preference:** Review means explain first. Do not silently apply fixes or introduce optional defensive behavior; distinguish required corrections from optional improvements and obtain the user's instruction before editing reviewed code.

**Concepts covered:** Engine manages connections; conn is the active connection/transaction. Function parameter names receive the objects passed. genres receives the list of Genre instances, while genre_cache maps names to local IDs. origin_country remains list[str] because its JSON entries are strings, not nested objects.

## Implemented — 2026-11-02 (supersedes the wrap-up plan above)

- [x] Moved existing table sections into insert_movie, insert_genres, insert_companies in ingestion_process.py, preserving comments and existing SQL behavior.
- [x] ingestion() supplies one conn inside one transaction per movie; run.py/main() is unchanged.
- [x] insert_movie returns the local lastrowid for junctions; relationship helpers receive the current movie's lists and working cache copies.
- [x] Shared caches publish only after outer commit; failures roll back all this movie's writes. Fixed company_autoinc_idi typo.
- [x] Seven isolated SQLite tests pass, including genre reuse, movie-wide rollback, and preservation of earlier committed movies. No live MySQL/API ingestion was run.

Next: countries, languages, then actors/directors/writers. Country-name lookup, credits/person-ID prerequisites, existing-movie backfill, and MySQL verification remain open. Stage timers keep their names but now exclude the final shared commit; pipeline total includes it.

## Country reference ready — 2026-11-02

- [x] Add country_names.py in the movie folder with 251 TMDB country/territory code-to-English-name entries, including codes outside the current movies.
- [ ] Import country_names from backend.data_ingestion.movies.country_names in the country implementation and use it for the required Countries.name value. Do not confuse this mapping with the code-to-local-ID cache.
- [ ] Implement country cache/preload and country/movie relationship writes. No ingestion logic or database data was changed while creating the reference.

## Country pair implemented — 2026-11-02

- [x] Countries + MovieOriginCountries: user-written logic corrected for small naming/syntax/result-capture errors. Nine isolated tests pass, including multiple origins/cache reuse and rollback for unknown codes. No live ingestion run.
- [ ] Next: Languages + MovieLanguages using the same helper/cache pattern. Four table pairs remain. Duplicate origin input is not deduplicated; unknown reference keys currently raise KeyError.

## Combined reference dictionaries — 2026-11-02

User requested a full language mapping alongside countries and a fitting module name. Renamed country_names.py to reference_names.py in backend/data_ingestion/movies. It contains country_names (251 preserved country/territory entries) and language_names (all 187 entries returned by TMDB configuration/languages, code to english_name). Updated the ingestion country import; imports make no network calls. Both dictionaries validated and all nine isolated ingestion tests pass. No model/schema or database changes; language insertion is still unfinished and the current Languages schema still stores only name. Use language_names[language.iso_639_1] if an English reference name is wanted; do not assume a language-code database column was added.

## Spoken languages complete in code — 2026-11-02

- [x] Languages + MovieLanguages helper, cache/preload, working copy, timed call and post-commit publication. Uses language.name under the existing schema. Twelve isolated tests pass; no live MySQL check.\n- [ ] Next: inspect real credits payload, correct CastMember/CrewMember and add stable TMDB person identity safely, then implement Actors + MovieActors, Directors + MovieDirectors, Writers + MovieWriters. Existing-movie backfill is still open.

## People sections complete in code — 2026-11-02; resume here

- [x] Implement Actors/MovieActors, Directors/MovieDirectors, Writers/MovieWriters and credits fetch/validation, timed calls, cache resolution/working copies.
- [x] Add unique non-null tmdb_person_id to verified-empty local people tables. Migration is applied; no people batch inserted.
- [x] Seventeen isolated tests pass, including roles/duplicates/reuse and rollback at the writer link.
- [ ] USER NEXT: follow repository docs/MYSQL_BATCH_CHECK.md with one or two unstored TMDB IDs and inspect resulting rows/relationships. Existing IDs are skipped; no backfill feature exists yet.
- [ ] Record actual IDs/results and address any real MySQL/API differences before treating ingestion as end-to-end verified.
- [ ] Decide how to repair/backfill older movie rows; then select the next application milestone.

Directors: job == Director. Writers: department == Writing. Birth dates stay null. All planned table-pair helpers are now implemented; earlier open implementation checklists above are superseded. The assistant has not run live movie ingestion for this task.

## Request handling update — 2026-11-04

- [x] Implement configured retries for catalog, details and credits with existing timeouts and session cleanup. All 24 isolated tests pass.
- [ ] Confirm the desired policy when catalog pages still fail after retries (stop versus recorded partial success); current return-None/skip behavior remains.
- [ ] User verifies the controlled MySQL batch; backfill remains unfinished. Continue API/FastAPI learning as planned without assuming live verification has happened.

## FastAPI starter and backend layout ready — 2026-11-04

- [x] Separate web_api, data_ingestion and database under backend; update imports/commands and preserve benchmark history.
- [x] Minimal FastAPI app in backend/web_api/main.py, local .venv/dependencies; 24 tests and in-process docs/OpenAPI checks pass.
- [ ] Next: understand FastAPI app/route decorators and add the first route yourself. Start with .\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --reload from repo root.
- [ ] Live ingestion verification/backfill and catalog failure policy still need resolution; web API setup does not execute ingestion.

## Resume with implementation — 2026-11-06

1. Use Software Development/FastAPI Topics 4–18 as references rather than prerequisites.
2. User writes the first route in backend/web_api/main.py; review and explain before changing their code.
3. Add a small movie list/detail feature, applying input/output models, SQLAlchemy and focused tests as needed.
4. Verify the controlled MySQL ingestion batch before relying on complete movie relationships. Backfill, catalog failure policy and later measured pipeline optimization remain open.
5. Build React against working endpoints. Local MySQL remains current; no hosting provider or database migration has been selected.
