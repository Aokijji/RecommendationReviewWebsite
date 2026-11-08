# RR — Decisions and Open Questions

Updated: 2026-11-01. Related: [[Projects/RR/Project Context]] · [[Projects/RR/Next Steps]].

## Decisions and reasoning

| Decision | Basis and reasoning | Status |
|---|---|---|
| Understand the benchmark before changing it | User identified this as the unfamiliar part of the code and started with context managers and generators. | User-confirmed learning priority. |
| Keep project memory in `Projects/RR` and learning notes in the benchmarking folder | Reuses the vault's existing Projects folder and keeps reusable Python explanations separate from changing project status. | Organization chosen in this chat. |
| Describe current code separately from architecture plans | Existing hierarchy notes and README contain earlier stages and intended features. Mixing them would mislead future chats. | Documentation rule used in this update. |
| Explain timers, orchestration, and persistence together | `yield` explains control flow, but understanding the whole process also requires shared dictionaries, failure status, and JSON writing. | Documentation structure chosen in this chat. |

## Current implementation choices, not new endorsements

- Stage durations accumulate by name so repeated per-movie blocks produce one total per stage.
- Elapsed time includes network/database waiting because the helper uses `perf_counter()`.
- Status defaults to failed and becomes success only after the timed pipeline returns normally.
- JSON history uses a temporary file and replacement; it assumes one writer and valid existing history.
- Existing Movies rows are skipped, so reruns can measure a different workload.

See [[Data Engineering/Benchmarking/RR Benchmarking - Complete Walkthrough]] for the exact mechanics and limits.

## Open questions

1. **Product scope:** What is the first usable movie MVP: ratings/reviews, user-authored recommendations, recommendation ratings, generated suggestions, or a smaller combination?
2. **Completeness:** Should a run with skipped failed catalog pages count as success, partial success, or failure?
3. **Recovery:** How should partially inserted movies be identified and repaired if their movie row already causes them to be skipped?
4. **Transactions — decided 2026-11-01:** One transaction per movie covering its row and relationships. Implement next session via helpers receiving the same conn. Cache publication must wait for the outer commit; the exact pending-cache implementation remains to choose.
5. **Benchmark comparisons:** Is the target a fresh database load, a rerun that skips existing rows, incremental ingestion, or all three measured separately?
6. **History fields:** Are timestamps, code version, record counts, and exception details needed? Current JSON has only attempt number, total, stages, and status.
7. **Concurrency:** Will ingestion remain single-process? Current history writing is not coordinated across concurrent runs.
8. **Application architecture:** Are React and FastAPI still the intended choices? Existing notes propose them; this chat does not reconfirm them.

These questions are preserved for later discussion; they do not block learning the existing benchmark.

## Session decisions — 2026-11-01

- Refactor existing sections now rather than waiting until all table sections are finished. User recognized that ingestion() can coordinate functions using their existing logic; the shared transaction also improves failure behavior.
- Helpers receive the active conn, local movie ID where needed, current movie data list, and table cache. A helper opening its own engine.begin() would defeat the intended shared transaction.
- Review requests require an explanation before changes. Necessary error fixes and optional additions must be distinguished; the earlier automatic company rewrite made unfamiliar changes that the user wanted to understand.
- Country origin is a string list; no Country Pydantic model/alias is needed. Country-name lookup remains future work.

## Refactor implementation — 2026-11-02

Shared per-movie connection/transaction is implemented for existing movie, genre, company sections. Chose per-movie cache copies for clarity; shared cache updates occur after successful commit. Kept helpers in ingestion_process.py and preserved existing SQL/comments to minimize scope. Seven isolated tests pass; MySQL verification/backfill remain separate work. Individual insert-stage timings exclude the final shared commit; pipeline total includes it.

## Delegated people implementation — 2026-11-02

User chose to delegate the repetitive final people sections after learning the shared pattern, then personally verify MySQL. Implemented cache-aside by person ID, per-role deduplication and shared transaction. Chose job == Director for directors and department == Writing for writers; all writing jobs are included and the person is linked once per movie. Birth dates remain null because credits do not supply them. Applied unique person-ID schema columns only after verifying all three tables empty. All planned helper sections are implemented; live batch verification and existing-movie backfill remain unresolved.

## Backend organization — 2026-11-04

Chose one backend package with web_api, data_ingestion, database subpackages: both the web API and ingestion are backend work but have separate entry points and responsibilities. TMDB client belongs to ingestion/clients, distinct from our own FastAPI API. Started with one minimal web_api/main.py instead of prebuilding routing/auth layers the user wants to learn. Installed dependencies into project .venv rather than global Python. Ingestion logic and history preserved; imports and run commands migrated.

## Learning direction — 2026-11-06

User explicitly changed to implementation-led learning: write concise reference notes, then consult them while building. Do not require finishing all 18 topics before implementation or silently build the whole API. Continue local MySQL development; hosting and PostgreSQL migration remain optional, unselected decisions. Preserve explain-before-edit behavior when reviewing user code.
