# Verify a small movie batch in MySQL

The actor/director/writer sections are implemented. Seventeen isolated tests
pass; they use SQLite and mocked API responses, not a live MySQL ingestion.
The assistant applied the people-ID schema migration but left this batch to you.

1. Confirm `.env` targets your test database and MySQL is running.
2. Choose one or two TMDB movie IDs not already in `Movies`:

   ```sql
   SELECT movie_id, tmdb_id, title FROM Movies WHERE tmdb_id IN (550, 680);
   ```

   Those IDs are examples. If they already exist, choose different ones.
   The normal pipeline skips existing movies. For an intentional replay,
   use the option below.

3. From the repository root, invoke only your selected IDs (replace the examples):

   ```powershell
   python -c "from backend.data_ingestion.movies.ingestion_process import ingestion; stages = {}; ingestion([550, 680], stages); print(stages)"
   ```

   This performs real inserts. It bypasses catalog discovery and the `run.py`
   attempt-history writer, so it does not start the full popular-movie batch.
   Normal `python -m backend.data_ingestion.movies.run` still discovers pages 1–29.

4. Inspect the movie and related people using your chosen IDs:

   ```sql
   SELECT m.tmdb_id, a.tmdb_person_id, a.name, a.popularity
   FROM Movies m
   JOIN MovieActors ma ON ma.movie_id = m.movie_id
   JOIN Actors a ON a.actor_id = ma.actor_id
   WHERE m.tmdb_id IN (550, 680);

   SELECT m.tmdb_id, d.tmdb_person_id, d.name, d.birth_date
   FROM Movies m
   JOIN MovieDirectors md ON md.movie_id = m.movie_id
   JOIN Directors d ON d.director_id = md.director_id
   WHERE m.tmdb_id IN (550, 680);

   SELECT m.tmdb_id, w.tmdb_person_id, w.name, w.birth_date
   FROM Movies m
   JOIN MovieWriters mw ON mw.movie_id = m.movie_id
   JOIN Writers w ON w.writer_id = mw.writer_id
   WHERE m.tmdb_id IN (550, 680);
   ```

5. Compare with the movie's TMDB credits. Directors match `job == "Director"`;
   writers match `department == "Writing"`. Multiple jobs create one link per
   person/role/movie. Different people may share a name. Director/writer birth
   dates remain null because movie credits do not supply them.

6. To exercise the writes again for a stored movie, pass
   `reprocess_existing=True`. The example below uses the verified TMDB ID
   for The Elephant Man.

   ```powershell
   .\.venv\Scripts\python.exe -c "from backend.data_ingestion.movies.ingestion_process import ingestion; ingestion([1955], reprocess_existing=True)"
   ```

   This reuses the local movie ID and adds only missing links. The movie's
   existing metadata and links stay in place. Compare the local ID and
   relationship counts before and after the replay.

Each movie's inserts share one transaction. A failure stops ingestion and rolls
back the current movie; earlier committed movies remain. Do not clear existing
data merely to make the test run. Record the chosen IDs and results afterward.
