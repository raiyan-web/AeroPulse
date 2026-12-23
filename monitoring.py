
import re
from pathlib import Path
from datetime import datetime

import pandas as pd


LOG_FILE = Path("collector.log")

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S,%f"


def get_collection_run_history():

    if not LOG_FILE.exists():
        raise FileNotFoundError("collector.log was not found.")

    records = []

    success_pattern = re.compile(
        r"Collection completed\. Saved observations: (\d+)"
        r"(?: \| Duration: ([\d.]+) seconds)?"
    )

    failed_pattern = re.compile(r"Collection failed\.")
    duration_pattern = re.compile(
        r"Collection attempt duration: ([\d.]+) seconds"
    )

    with LOG_FILE.open("r", encoding="utf-8") as file:

        for line in file:

            parts = line.strip().split(" | ", 2)

            if len(parts) != 3:
                continue

            try:
                timestamp = datetime.strptime(
                    parts[0], TIMESTAMP_FORMAT
                )
            except ValueError:
                continue

            message = parts[2]

            success = success_pattern.search(message)

            if success:
                records.append({
                    "collected_at": timestamp,
                    "status": "Success",
                    "records_saved": int(success.group(1)),
                    "duration_seconds": (
                        float(success.group(2))
                        if success.group(2) else None
                    )
                })
                continue

            if failed_pattern.search(message):
                records.append({
                    "collected_at": timestamp,
                    "status": "Failed",
                    "records_saved": 0,
                    "duration_seconds": None
                })
                continue

            duration = duration_pattern.search(message)

            if duration and records and records[-1]["status"] == "Failed":
                if records[-1]["duration_seconds"] is None:
                    records[-1]["duration_seconds"] = float(
                        duration.group(1)
                    )

    return pd.DataFrame(records)


def get_collection_monitoring_summary():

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

    successful = history[history["status"] == "Success"]
    failed = history[history["status"] == "Failed"]

    last_success = (
        successful["collected_at"].max()
        if not successful.empty else None
    )

    minutes_since_success = (
        round(
            (datetime.now() - last_success).total_seconds() / 60,
            2
        )
        if last_success is not None else None
    )

    durations = history["duration_seconds"].dropna()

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
