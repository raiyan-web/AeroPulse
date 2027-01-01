
import time
import requests
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from database import get_connection
from opensky_auth import get_opensky_response

OPENSKY_URL = "https://opensky-network.org/api/states/all"


def to_float(value):
    if value is None:
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def to_bool(value):
    if isinstance(value, bool):
        return value

    if value in (0, 1):
        return bool(value)

    return None


def to_timestamp(value):
    if value is None:
        return None

    try:
        return datetime.fromtimestamp(
            float(value), tz=timezone.utc
        )
    except (ValueError, TypeError, OSError, OverflowError):
        return None


def collect_snapshot_data():
    """Fetch OpenSky data and save aircraft observations."""

    print("Fetching OpenSky aircraft data...")

    response = get_opensky_response(
        OPENSKY_URL,
        timeout=30,
    )


    response.raise_for_status()
    payload = response.json()

    observed_at = to_timestamp(payload.get("time"))

    if observed_at is None:
        observed_at = datetime.now(timezone.utc)

    states = payload.get("states") or []

    if not states:
        print("No aircraft records returned by OpenSky.")
        return 0

    records = []

    for state in states:
        if not state or len(state) < 17:
            continue

        records.append((
            observed_at,
            state[0],
            (state[1] or "").strip() or None,
            state[2],
            to_timestamp(state[3]),
            to_timestamp(state[4]),
            to_float(state[5]),
            to_float(state[6]),
            to_float(state[7]),
            to_float(state[13]),
            to_float(state[9]),
            to_float(state[10]),
            to_float(state[11]),
            to_bool(state[8]),
            Jsonb(state[12]) if state[12] is not None else None,
            state[14],
            to_bool(state[15]),
            state[16]
        ))

    if not records:
        print("No valid aircraft records to save.")
        return 0

    insert_query = """
        INSERT INTO aircraft_observations (
            observed_at,
            icao24,
            callsign,
            origin_country,
            time_position,
            last_contact,
            longitude,
            latitude,
            baro_altitude,
            geo_altitude,
            velocity,
            true_track,
            vertical_rate,
            on_ground,
            sensors,
            squawk,
            spi,
            position_source
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.executemany(insert_query, records)

    print(f"Successfully saved {len(records)} aircraft observations.")
    print("Snapshot time:", observed_at)

    return len(records)


def collect_snapshot():
    """Collect aircraft data and record the run in Neon."""

    started_at = datetime.now(timezone.utc)
    start_timer = time.monotonic()

    # Create a Running record before starting collection.
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO collection_runs (
                    started_at,
                    status
                )
                VALUES (%s, 'Running')
                RETURNING id
                """,
                (started_at,)
            )
            run_id = cur.fetchone()[0]

    print(f"Collection run #{run_id} started.")

    try:
        records_saved = collect_snapshot_data()
        duration = round(
            time.monotonic() - start_timer, 2
        )

    except Exception as error:
        duration = round(
            time.monotonic() - start_timer, 2
        )

        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE collection_runs
                        SET
                            finished_at = %s,
                            status = 'Failed',
                            records_saved = 0,
                            duration_seconds = %s,
                            error_message = %s
                        WHERE id = %s
                        """,
                        (
                            datetime.now(timezone.utc),
                            duration,
                            str(error)[:2000],
                            run_id
                        )
                    )

            print(f"Collection run #{run_id} marked as Failed.")

        except Exception as monitoring_error:
            print(
                "Could not update failed collection status:",
                monitoring_error
            )

        raise

    # Mark the run as successful after aircraft data is saved.
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE collection_runs
                SET
                    finished_at = %s,
                    status = 'Success',
                    records_saved = %s,
                    duration_seconds = %s,
                    error_message = NULL
                WHERE id = %s
                """,
                (
                    datetime.now(timezone.utc),
                    records_saved,
                    duration,
                    run_id
                )
            )

    print(f"Collection run #{run_id} completed successfully.")
    print("Records saved:", records_saved)
    print("Duration:", duration, "seconds")

    return records_saved


if __name__ == "__main__":
    try:
        total = collect_snapshot()
        print("Collection completed. Records:", total)

    except requests.RequestException as error:
        print("OpenSky API request failed:", error)

    except Exception as error:
        print("Collection failed:", error)
        raise
