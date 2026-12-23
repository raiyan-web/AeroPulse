import os

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

load_dotenv()

BATCH_SIZE = 2000

COLUMNS = """
    id, observed_at, icao24, callsign, origin_country,
    time_position, last_contact, longitude, latitude,
    baro_altitude, geo_altitude, velocity, true_track,
    vertical_rate, on_ground, sensors, squawk, spi,
    position_source
"""

INSERT_SQL = f"""
    INSERT INTO public.aircraft_observations ({COLUMNS})
    VALUES ({", ".join(["%s"] * 19)})
    ON CONFLICT (id) DO NOTHING
"""


def main():
    local_required = ["DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    missing = [key for key in local_required if not os.getenv(key)]

    if missing:
        raise RuntimeError(f"Missing local settings: {', '.join(missing)}")

    neon_url = os.getenv("DATABASE_URL")
    if not neon_url:
        raise RuntimeError("DATABASE_URL is missing.")

    print("Connecting to local PostgreSQL and Neon...")

    with psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    ) as source, psycopg.connect(
        neon_url,
        sslmode="require",
        connect_timeout=10,
            autocommit=True,
    ) as target:

        with source.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM public.aircraft_observations")
            local_count = cur.fetchone()[0]

        with target.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM public.aircraft_observations")
            cloud_before = cur.fetchone()[0]

        print(f"Local records: {local_count:,}")
        print(f"Existing Neon records: {cloud_before:,}")
        print(f"Migration batch size: {BATCH_SIZE:,}")

        inserted_total = 0

        with source.cursor(name="aeropulse_migration_cursor") as source_cur:
            source_cur.execute(
                f"SELECT {COLUMNS} "
                "FROM public.aircraft_observations ORDER BY id"
            )

            while True:
                rows = source_cur.fetchmany(BATCH_SIZE)

                if not rows:
                    break

                prepared = []
                for row in rows:
                    values = list(row)

                    if values[15] is not None:
                        values[15] = Jsonb(values[15])

                    prepared.append(tuple(values))

                with target.transaction():
                    with target.cursor() as target_cur:
                        target_cur.executemany(INSERT_SQL, prepared)
                        inserted_total += target_cur.rowcount

                print(
                    f"Processed {source_cur.rownumber:,} source rows | "
                    f"New records inserted: {inserted_total:,}"
                )

        with target.cursor() as cur:
            cur.execute("""
                SELECT setval(
                    pg_get_serial_sequence(
                        'public.aircraft_observations', 'id'
                    ),
                    COALESCE(MAX(id), 1),
                    MAX(id) IS NOT NULL
                )
                FROM public.aircraft_observations;
            """)

            cur.execute(
                "SELECT COUNT(*) FROM public.aircraft_observations"
            )
            cloud_after = cur.fetchone()[0]

        print("\n--- Migration summary ---")
        print(f"Local source records: {local_count:,}")
        print(f"Neon records before: {cloud_before:,}")
        print(f"New records inserted: {inserted_total:,}")
        print(f"Neon records after: {cloud_after:,}")

        if cloud_after >= local_count:
            print("Migration count check: PASSED")
        else:
            print("Migration count check: REVIEW REQUIRED")


if __name__ == "__main__":
    main()
