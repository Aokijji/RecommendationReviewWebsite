"""Upgrade the configured MySQL schema before starting the web API."""

from pathlib import Path

from sqlalchemy import text

from backend.web_api.main import engine


SCORES = (
    ("Ratings", "movie_id", "ratings_chk_1", "ck_movie_rating_100", "uq_movie_rating_author"),
    ("RecommendationRatings", "recommendation_id", "recommendationratings_chk_1",
     "ck_recommendation_rating_100", "uq_recommendation_vote"),
)


def migrate():
    with engine.begin() as conn:
        # 1. Check both score tables for duplicates before changing the schema.
        for table, target, *_ in SCORES:
            duplicate = conn.execute(text(f"""
                SELECT {target}, user_id FROM {table}
                GROUP BY {target}, user_id HAVING COUNT(*) > 1 LIMIT 1
            """)).first()
            if duplicate is not None:
                raise RuntimeError(f"Resolve duplicate scores in {table} before migrating.")

        # 2. Create the session table if an earlier run has not already created it.
        session_file = Path(__file__).with_name("migrations") / "20261108_user_sessions.sql"
        session_sql = session_file.read_text(encoding="utf-8")
        conn.execute(text(session_sql.replace("CREATE TABLE UserSessions", "CREATE TABLE IF NOT EXISTS UserSessions")))

        # 3. Find tables still using the old score scale and mark their existing rows.
        for table, target, old_check, new_check, unique in SCORES:
            old_scale = conn.execute(text("""
                SELECT 1 FROM information_schema.TABLE_CONSTRAINTS
                WHERE TABLE_SCHEMA = DATABASE() AND LOWER(TABLE_NAME) = LOWER(:table)
                  AND CONSTRAINT_NAME = :constraint_name
            """), {"table": table, "constraint_name": old_check}).first()
            if old_scale is not None:
                conn.execute(text(f"""
                    ALTER TABLE {table}
                        DROP CHECK {old_check},
                        ADD CONSTRAINT {new_check} CHECK (rating BETWEEN 1 AND 100),
                        ADD CONSTRAINT {unique} UNIQUE ({target}, user_id),
                        ADD COLUMN rr_legacy_scale TINYINT NOT NULL DEFAULT 1
                """))
            pending = conn.execute(text("""
                SELECT 1 FROM information_schema.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE() AND LOWER(TABLE_NAME) = LOWER(:table)
                  AND COLUMN_NAME = 'rr_legacy_scale'
            """), {"table": table}).first()
            if pending is not None:
                # 3.1. Convert the marked rows and clear their marker in the same update.
                # If migration stops here, a rerun can finish without rescaling those scores.
                conn.execute(text(f"""
                    UPDATE {table} SET rating = rating * 20, rr_legacy_scale = 0
                    WHERE rr_legacy_scale = 1
                """))
                conn.execute(text(f"ALTER TABLE {table} DROP COLUMN rr_legacy_scale"))

        # 4. Store one follow link per pair of users and remove links when either user is deleted.
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS UserFollows (
                follower_id INT NOT NULL,
                followed_id INT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (follower_id, followed_id),
                CONSTRAINT ck_distinct_follow CHECK (follower_id <> followed_id),
                FOREIGN KEY (follower_id) REFERENCES Users(user_id) ON DELETE CASCADE,
                FOREIGN KEY (followed_id) REFERENCES Users(user_id) ON DELETE CASCADE
            )
        """))
    print("Community schema is ready.")


if __name__ == "__main__":
    migrate()
