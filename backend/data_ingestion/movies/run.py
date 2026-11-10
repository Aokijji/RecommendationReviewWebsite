

# Importing ids for insertion process
from backend.data_ingestion.movies.get_ids import CATALOG_PAGES, pull_movie_ids
from backend.data_ingestion.movies.failures import failure_details

from backend.data_ingestion.movies.ingestion_process import ingestion
from backend.data_ingestion.benchmarking.runtime import load_attempts, timer, save_attempt
from pathlib import Path

HISTORY_PATH = Path(__file__).resolve().parents[1] / "benchmarking" / "runs.json"


def run_batch(pages, movie_ids=(), *, recovery_of=None, history_path=HISTORY_PATH):
    # Check the history before fetching pages or committing any movie rows.
    load_attempts(history_path)
    stages = {}
    total = {}
    status = "failed"
    movie_ids = list(movie_ids)
    requested_movie_ids = list(dict.fromkeys(movie_ids))
    pages = list(pages)
    failed_pages = []
    page_failures = {}
    pending_pages = pages
    pages_fetched = 0
    progress = {"pending": dict.fromkeys(movie_ids), "processed": 0, "skipped": 0,
                "stage": "discovery", "movie_id": None}
    failure = None
    try:
        with timer("total_seconds", total):
            # 1. Pull only the requested pages and keep the ones we still need.
            if pages:
                with timer("get_ids", stages):
                    discovered_ids, failed_pages = pull_movie_ids(pages, page_failures=page_failures)
                pages_fetched = len(pages) - len(failed_pages)
                pending_pages = failed_pages
                movie_ids.extend(discovered_ids)

            # 2. Process the IDs we have, even if a page is still unavailable.
            if pages and pages_fetched == 0 and not movie_ids:
                raise RuntimeError("No catalog pages could be fetched.")
            if movie_ids:
                ingestion(movie_ids, stages, progress=progress)
        status = "partial" if failed_pages else "success"
    except (Exception, KeyboardInterrupt) as error:
        # 3. Save where the run stopped. The pending list also includes unattempted movies.
        failure = {"stage": progress["stage"], **failure_details(error)}
        if progress["movie_id"] is not None:
            failure["movie_id"] = progress["movie_id"]
        raise
    finally:
        # Both timers record elapsed time before this runs, including on failure.
        recovery = {
            "pending_pages": pending_pages,
            "pending_movie_ids": list(progress["pending"]),
            "processed_movies": progress["processed"],
            "skipped_movies": progress["skipped"],
        }
        if failure is not None:
            recovery["failure"] = failure
        if recovery_of is not None:
            recovery["recovery_of"] = recovery_of
        # 4. Record what this run processed so the timing can be compared later.
        total_seconds = total["total_seconds"]
        if recovery_of is not None:
            workload = "recovery"
        elif progress["processed"] and progress["skipped"]:
            workload = "mixed"
        elif progress["processed"]:
            workload = "new_import"
        elif progress["skipped"] and not progress["pending"]:
            workload = "existing_movie_skip"
        else:
            workload = "no_commits"

        attempt = save_attempt(
            history_path,
            total_seconds,
            stages,
            status,
            len(movie_ids),
            catalog={
                "pages_requested": len(pages),
                "pages_fetched": pages_fetched,
                "failed_pages": failed_pages,
                "page_failures": page_failures,
            },
            recovery=recovery,
            benchmark={
                "workload": workload,
                "requested_movie_ids": requested_movie_ids,
                "requested_pages": pages,
                "unique_movie_count": len(set(movie_ids)),
                "committed_movies_per_minute": (
                    progress["processed"] * 60 / total_seconds if total_seconds > 0 else None
                ),
            },
        )
        print(f"Catalog pages fetched: {pages_fetched} of {len(pages)}")
        if failed_pages:
            print("Failed catalog pages: " + ", ".join(map(str, failed_pages)))
        print(f"Ingestion status: {status} (attempt {attempt['attempt']})")
    return attempt


def main():
    run_batch(CATALOG_PAGES)


if __name__ == "__main__":
    main()

