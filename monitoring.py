
from datetime import datetime, timezone

import pandas as pd

from database import get_connection


def get_collection_run_history():
    """Retrieve collection history directly from Neon."""

    query = """
        SELECT
            started_at AS collected_at,
            status,
            records_saved,
            duration_seconds
        FROM collection_runs
        ORDER BY started_at ASC
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    columns = [
        "collected_at",
        "status",
        "records_saved",
        "duration_seconds"
    ]

    return pd.DataFrame(rows, columns=columns)


def get_collection_monitoring_summary():
    """Calculate collection monitoring metrics from Neon."""

    history = get_collection_run_history()

    if history.empty:
        return pd.DataFrame([{
            "successful_cycles": 0,
            "failed_cycles": 0,
            "total_records_saved": 0,
            "average_records_per_cycle": 0,
            "average_duration_seconds": None,
            "last_successful_collection": None,
            "minutes_since_last_success": None
        }])

    successful = history[
        history["status"] == "Success"
    ]

    failed = history[
        history["status"] == "Failed"
    ]

    last_success = (
        successful["collected_at"].max()
        if not successful.empty else None
    )

    minutes_since_success = None

    if last_success is not None:
        now = datetime.now(timezone.utc)

        if last_success.tzinfo is None:
            last_success = last_success.replace(
                tzinfo=timezone.utc
            )

        minutes_since_success = round(
            (now - last_success).total_seconds() / 60,
            2
        )

    durations = history[
        "duration_seconds"
    ].dropna()

    return pd.DataFrame([{
        "successful_cycles": len(successful),
        "failed_cycles": len(failed),
        "total_records_saved": int(
            successful["records_saved"].sum()
        ),
        "average_records_per_cycle": round(
            successful["records_saved"].mean(), 2
        ) if not successful.empty else 0,
        "average_duration_seconds": round(
            durations.mean(), 2
        ) if not durations.empty else None,
        "last_successful_collection": last_success,
        "minutes_since_last_success": minutes_since_success
    }])
