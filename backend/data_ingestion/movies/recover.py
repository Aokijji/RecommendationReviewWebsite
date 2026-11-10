import argparse

from backend.data_ingestion.benchmarking.runtime import load_attempts
from backend.data_ingestion.movies.run import HISTORY_PATH, run_batch


# ----------------------------------------------------------------------------
# Retry the unfinished pages and movies from a saved ingestion attempt
# ----------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Retry unfinished work from an ingestion attempt.")
    parser.add_argument("attempt", type=int, help="Attempt number from runs.json")
    args = parser.parse_args()

    # 1. Find the saved attempt and pull the IDs and pages that are still pending.
    attempt = next((entry for entry in load_attempts(HISTORY_PATH) if entry["attempt"] == args.attempt), None)
    if attempt is None:
        parser.error(f"Attempt {args.attempt} was not found in runs.json.")

    recovery = attempt.get("recovery")
    if recovery is None:
        # Older partial attempts can still retry the catalog pages they recorded.
        if attempt["status"] != "partial":
            parser.error("This attempt predates recovery and has no pending work recorded.")
        pages = attempt.get("catalog", {}).get("failed_pages", [])
        movie_ids = []
    else:
        pages = recovery["pending_pages"]
        movie_ids = recovery["pending_movie_ids"]

    if not pages and not movie_ids:
        print(f"Attempt {args.attempt} has no pending work.")
        return

    # 2. Run the same ingestion code and save the result as a new attempt.
    run_batch(pages, movie_ids, recovery_of=args.attempt)


if __name__ == "__main__":
    main()
