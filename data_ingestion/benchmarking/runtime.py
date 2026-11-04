"""Reusable elapsed-time measurement and separate JSON history storage."""

import json
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter


@contextmanager
def timer(name, measurements):
    """Add elapsed seconds to a named measurement, even if the block fails."""
    started = perf_counter()
    try:
        yield
    finally:
        measurements[name] = measurements.get(name, 0.0) + (
            perf_counter() - started
        )


def save_attempt(path, total_seconds, stages, status, movie_count):
    """Append one attempt to a JSON array, preserving previous attempts."""
    path = Path(path)
    attempts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    attempt = {
        "attempt": max((run["attempt"] for run in attempts), default=0) + 1,
        "total_seconds": total_seconds,
        "movie_count": movie_count,
        "stages": dict(stages),
        "status": status,
    }
    attempts.append(attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace the history only after the complete updated JSON has been written.
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(attempts, indent=4) + "\n", encoding="utf-8")
    temporary_path.replace(path)
    return attempt
