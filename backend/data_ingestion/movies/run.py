

# Importing ids for insertion process
from backend.data_ingestion.movies.get_ids import pull_movie_ids

from backend.data_ingestion.movies.ingestion_process import ingestion
from backend.data_ingestion.benchmarking.runtime import timer, save_attempt
from pathlib import Path

def main():
    stages = {}
    total = {}
    status = "failed"
    movie_count = 0
    try:
        with timer("total_seconds", total):
            with timer("get_ids", stages):
                movie_ids = pull_movie_ids()
                movie_count = len(movie_ids)
            #print(movie_ids)
            ingestion(movie_ids, stages)
        status = "success"
    finally:
        # Both timers record elapsed time before this runs, including on failure.
        save_attempt(
            Path(__file__).resolve().parents[1] / "benchmarking" / "runs.json",
            total["total_seconds"],
            stages,
            status,
            movie_count,
        )


if __name__ == "__main__":
    main()

