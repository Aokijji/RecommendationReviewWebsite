# RR — Start Here

Updated: 2026-11-06.

RR is the Recommendation & Review project at `C:\Projects\RecommendationReviewWebsite`. The current focus is learning FastAPI and adding the first application API route; existing ingestion remains a separate backend package.

1. Read [[Projects/RR/Project Context|Project Context]] for goals, scope, verified implementation, and constraints.
2. Read [[Projects/RR/Decisions and Open Questions|Decisions and Open Questions]] for rationale and unresolved choices.
3. Continue from [[Projects/RR/Next Steps|Next Steps]].

**Current learning route:** Implement FastAPI locally; consult [[Software Development/FastAPI/0. Topic Overview|FastAPI reference notes]] as needed. Then build React. Local MySQL stays in use; hosting/migration remain undecided.

**For future chats:** Read these RR notes, then inspect relevant current source. Distinguish user-confirmed goals, code-confirmed behavior, historical plans, and assumptions. Update existing notes after meaningful changes; keep this entry point short. Do not treat old plans or recorded benchmark results as proof of the present database state.

**Next action:** Learn/add your first route in backend/web_api/main.py. From the repository root run .\.venv\Scripts\python.exe -m uvicorn backend.web_api.main:app --reload. Backend hierarchy is reorganized; 24 tests pass. Ingestion batch verification, backfill and catalog failure policy remain open.

**Data references supplied 2026-11-01:** [[Projects/RR/Movie Detail Response|Single movie detail JSON]] · [[Projects/RR/Database Schema|Database schema]]. Read these before discussing payload mapping or table definitions.

**Standing preference:** Update context and todo proactively after major changes and session wrap-ups; the user should not need to request it each time.

**Review preference:** Explain findings before editing; do not silently add fixes or optional behavior to code the user asks you to check.

**Current structure:** backend/web_api (FastAPI), backend/data_ingestion (clients, movies, benchmarking), backend/database (connection and migrations). Root .env stays put. See README for updated commands.
