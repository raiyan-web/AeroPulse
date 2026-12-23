
import requests
from datetime import datetime, timezone

from psycopg.types.json import Jsonb

from database import get_connection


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


def collect_snapshot():
    print("Fetching OpenSky aircraft data...")

    response = requests.get(
        OPENSKY_URL,
        timeout=30
    )

    response.raise_for_status()
    payload = response.json()

    # Use the API snapshot timestamp for all records in this batch.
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


if __name__ == "__main__":
    try:
        total = collect_snapshot()
        print("Collection completed. Records:", total)

    except requests.RequestException as error:
        print("OpenSky API request failed:", error)

    except Exception as error:
        print("Collection failed:", error)
        raise
