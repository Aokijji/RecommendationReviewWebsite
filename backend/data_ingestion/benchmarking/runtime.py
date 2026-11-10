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


def load_attempts(path):
    path = Path(path)
    # A cleared history starts a new list. Keep existing entries when the file has data.
    contents = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    if not contents.strip():
        return []
    try:
        attempts = json.loads(contents)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid attempt history in {path}. Fix the JSON before running ingestion.") from error
    if not isinstance(attempts, list):
        raise ValueError(f"Attempt history in {path} must be a JSON list.")
    return attempts


def save_attempt(path, total_seconds, stages, status, movie_count, *, catalog=None, recovery=None, benchmark=None):
    """Append one attempt to a JSON array, preserving previous attempts."""
    path = Path(path)
    attempts = load_attempts(path)
    attempt = {
        "attempt": max((run["attempt"] for run in attempts), default=0) + 1,
        "total_seconds": total_seconds,
        "movie_count": movie_count,
        "stages": dict(stages),
        "status": status,
    }
    # 1. Add the catalog counts to this attempt when discovery returned a result.
    if catalog is not None:
        attempt["catalog"] = catalog
    if recovery is not None:
        attempt["recovery"] = recovery
    if benchmark is not None:
        attempt["benchmark"] = benchmark
    attempts.append(attempt)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace the history only after the complete updated JSON has been written.
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(json.dumps(attempts, indent=4) + "\n", encoding="utf-8")
    temporary_path.replace(path)
    return attempt
