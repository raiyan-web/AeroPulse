
import os

import psycopg
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    """Create and return an AeroPulse PostgreSQL connection."""

    required = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"]

    missing = [key for key in required if not os.getenv(key)]

    if missing:
        raise RuntimeError(
            f"Missing database configuration: {', '.join(missing)}"
        )

    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        connect_timeout=10,
    )


def test_connection():
    """Check whether AeroPulse can access PostgreSQL."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT current_database(), current_timestamp;"
            )
            result = cur.fetchone()

    return result


if __name__ == "__main__":
    try:
        database, timestamp = test_connection()

        print("AeroPulse database connection successful!")
        print("Database:", database)
        print("Server timestamp:", timestamp)

    except Exception as error:
        print("Database connection failed:", error)
