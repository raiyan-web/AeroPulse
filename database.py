
import os

import psycopg
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_setting(name, default=None):
    """Read configuration from environment variables or Streamlit secrets."""

    value = os.getenv(name)

    if value:
        return value

    try:
        return st.secrets.get(name, default)
    except Exception:
        return default


def get_connection():
    """Connect to the selected AeroPulse PostgreSQL database."""

    provider = get_setting("DB_PROVIDER", "local").strip().lower()

    if provider == "neon":
        database_url = get_setting("DATABASE_URL")

        if not database_url:
            raise RuntimeError("DATABASE_URL is missing.")

        return psycopg.connect(
            database_url,
            connect_timeout=10,
            sslmode="require",
        )

    if provider == "local":
        required = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"]
        config = {key: get_setting(key) for key in required}
        missing = [key for key, value in config.items() if not value]

        if missing:
            raise RuntimeError(
                f"Missing local database settings: {', '.join(missing)}"
            )

        return psycopg.connect(
            host=config["DB_HOST"],
            port=get_setting("DB_PORT", "5432"),
            dbname=config["DB_NAME"],
            user=config["DB_USER"],
            password=config["DB_PASSWORD"],
            connect_timeout=10,
        )

    raise RuntimeError(f"Unsupported database provider: {provider}")


def test_connection():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT current_database(), current_timestamp;"
            )
            return cur.fetchone()


if __name__ == "__main__":
    try:
        database, timestamp = test_connection()
        print("AeroPulse database connection successful!")
        print("Database:", database)
        print("Server timestamp:", timestamp)
    except Exception as error:
        print("Database connection failed:", error)
