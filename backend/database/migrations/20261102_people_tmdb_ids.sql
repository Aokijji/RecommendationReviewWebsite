-- Target: rr_database_test. Apply once after verifying ALL three tables are empty.
-- Existing populated people tables require identity backfill first; do not match by name.
-- This changes schema only; it does not fetch credits or insert people.

ALTER TABLE Actors
    ADD COLUMN tmdb_person_id INT NOT NULL,
    ADD CONSTRAINT uq_actors_tmdb_person_id UNIQUE (tmdb_person_id);

ALTER TABLE Directors
    ADD COLUMN tmdb_person_id INT NOT NULL,
    ADD CONSTRAINT uq_directors_tmdb_person_id UNIQUE (tmdb_person_id);

ALTER TABLE Writers
    ADD COLUMN tmdb_person_id INT NOT NULL,
    ADD CONSTRAINT uq_writers_tmdb_person_id UNIQUE (tmdb_person_id);
