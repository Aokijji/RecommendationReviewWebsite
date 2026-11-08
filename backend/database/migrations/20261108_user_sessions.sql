-- 1. Apply once to the configured MySQL database after the Users table exists.
CREATE TABLE UserSessions (
    -- 2. Store the token hash, the user it belongs to, and when it expires.
    session_hash CHAR(64) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    user_id INT NOT NULL,
    expires_at BIGINT NOT NULL,
    INDEX ix_user_sessions_expiration (expires_at),
    -- 3. Removing a user also removes their sessions.
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE
);
