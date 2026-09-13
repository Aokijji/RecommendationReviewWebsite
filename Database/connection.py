import os

import mysql.connector


def create_connection():
    """Create and return a connection to the existing MySQL database."""
    return mysql.connector.connect(
        host=os.getenv("TRACKER_DB_HOST", "localhost"),
        user=os.getenv("TRACKER_DB_USER", "root"),
        password=os.getenv("TRACKER_DB_PASSWORD", ""),
        database=os.getenv("TRACKER_DB_NAME", "your_database_name"),
    )
