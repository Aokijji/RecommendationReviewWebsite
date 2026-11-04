# RR project continuity

Read `TODO.md` and the relevant current code before continuing ingestion work.
The user's durable project context is in the Obsidian vault:
`C:\Vault me copy\Vault me local\Projects\RR\Start Here.md`.
Read its linked context, decisions, and next steps when relevant; source code
and inspected database state establish implementation, not historical plans.

The user explicitly requests proactive context maintenance. After major changes
and when the user signals a session/day wrap-up, update the existing RR context
and todo without needing a reminder. Record goals, constraints, decisions and
reasons, verified changes, unresolved questions, and concrete next steps. Keep
Start Here short. Do not claim unfinished insertion or backfill is complete.
This applies during active work; it does not imply an unattended daily task.

Preserve unrelated user edits. Follow filesystem permissions; if the vault path
is unavailable or not writable, report that and retain the update in the repo
until it can be saved with the required approval.

When the user asks to check/review code, explain findings before editing. They
are learning and want to understand each change. Do not treat a review request
as permission to rewrite code or add defensive behavior; distinguish necessary
fixes from optional improvements. Make changes when explicitly requested.
