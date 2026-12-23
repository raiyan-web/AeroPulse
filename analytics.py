
import pandas as pd

from database import get_connection


# Investigation thresholds, not automatic rejection rules
VELOCITY_REVIEW_THRESHOLD = 300
EXTREME_VELOCITY_THRESHOLD = 400
GROUND_SPEED_REVIEW_THRESHOLD = 50
ALTITUDE_REVIEW_THRESHOLD = 20000
VERTICAL_RATE_REVIEW_THRESHOLD = 30


def fetch_dataframe(query, params=None):
    """Execute SQL and return results as a Pandas DataFrame."""

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            columns = [column.name for column in cur.description]

    return pd.DataFrame(rows, columns=columns)


def get_overview_metrics():
    query = """
        SELECT
            COUNT(*) AS total_observations,
            COUNT(DISTINCT observed_at) AS total_snapshots,
            COUNT(DISTINCT icao24) AS unique_aircraft,
            COUNT(DISTINCT origin_country) AS countries
        FROM aircraft_observations;
    """
    return fetch_dataframe(query)




def get_snapshot_history():
    """Return historical aircraft activity for each snapshot."""

    query = """
        WITH snapshot_metrics AS (
            SELECT
                observed_at,

                COUNT(*) AS aircraft_count,

                COUNT(DISTINCT icao24) AS unique_aircraft,

                COUNT(*) FILTER (
                    WHERE on_ground IS FALSE
                ) AS airborne_count,

                COUNT(*) FILTER (
                    WHERE on_ground IS TRUE
                ) AS ground_count

            FROM aircraft_observations
            GROUP BY observed_at
        )

        SELECT
            observed_at,
            aircraft_count,
            unique_aircraft,
            airborne_count,
            ground_count,

            aircraft_count - LAG(aircraft_count) OVER (
                ORDER BY observed_at
            ) AS aircraft_change

        FROM snapshot_metrics
        ORDER BY observed_at ASC;
    """

    return fetch_dataframe(query)


def get_country_distribution(limit=10):
    """Return country-wise unique aircraft and observation counts."""

    query = """
        SELECT
            origin_country,
            COUNT(DISTINCT icao24) AS unique_aircraft,
            COUNT(*) AS observations
        FROM aircraft_observations
        WHERE origin_country IS NOT NULL
        GROUP BY origin_country
        ORDER BY unique_aircraft DESC
        LIMIT %s;
    """

    return fetch_dataframe(query, (limit,))

def get_flight_statistics():
    """Raw statistics, before applying validation rules."""

    query = """
        SELECT
            ROUND(AVG(baro_altitude)::numeric, 2)
                AS average_altitude_m,
            ROUND(AVG(velocity)::numeric, 2)
                AS average_velocity_ms,
            ROUND(MAX(baro_altitude)::numeric, 2)
                AS maximum_altitude_m,
            ROUND(MAX(velocity)::numeric, 2)
                AS maximum_velocity_ms
        FROM aircraft_observations
        WHERE baro_altitude IS NOT NULL
           OR velocity IS NOT NULL;
    """
    return fetch_dataframe(query)

def get_flight_behavior():
    """Analyze airborne and ground aircraft activity."""

    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
            ) AS airborne_observations,

            COUNT(*) FILTER (
                WHERE on_ground IS TRUE
            ) AS ground_observations,

            COUNT(DISTINCT icao24) FILTER (
                WHERE on_ground IS FALSE
            ) AS unique_airborne_aircraft,

            COUNT(DISTINCT icao24) FILTER (
                WHERE on_ground IS TRUE
            ) AS unique_ground_aircraft,

            ROUND(
                AVG(velocity) FILTER (
                    WHERE on_ground IS FALSE
                      AND velocity BETWEEN 0 AND 400
                )::numeric, 2
            ) AS average_airborne_speed_ms,

            ROUND(
                AVG(baro_altitude) FILTER (
                    WHERE on_ground IS FALSE
                      AND baro_altitude >= 0
                )::numeric, 2
            ) AS average_airborne_altitude_m,

            COUNT(*) FILTER (
                WHERE on_ground IS TRUE
                  AND velocity > 50
            ) AS ground_movement_review_records

        FROM aircraft_observations;
    """

    return fetch_dataframe(query)


def get_data_quality_summary():
    """Summarize missing and suspicious aircraft observations."""

    query = """
        SELECT
            COUNT(*) AS total_records,

            COUNT(*) FILTER (
                WHERE velocity IS NULL
            ) AS missing_velocity,

            COUNT(*) FILTER (
                WHERE baro_altitude IS NULL
            ) AS missing_altitude,

            COUNT(*) FILTER (
                WHERE latitude IS NULL
                   OR longitude IS NULL
            ) AS missing_coordinates,

            COUNT(*) FILTER (
                WHERE (latitude IS NOT NULL
                       AND latitude NOT BETWEEN -90 AND 90)
                   OR (longitude IS NOT NULL
                       AND longitude NOT BETWEEN -180 AND 180)
            ) AS invalid_coordinates,

            COUNT(*) FILTER (
                WHERE velocity < 0
            ) AS negative_velocity,

            COUNT(*) FILTER (
                WHERE velocity > %s
            ) AS velocity_above_300,

            COUNT(*) FILTER (
                WHERE velocity > %s
            ) AS velocity_above_400,

            COUNT(*) FILTER (
                WHERE on_ground IS TRUE
                  AND velocity > %s
            ) AS ground_high_velocity

        FROM aircraft_observations;
    """

    return fetch_dataframe(
        query,
        (
            VELOCITY_REVIEW_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD,
            GROUND_SPEED_REVIEW_THRESHOLD
        )
    )



def get_validation_summary():
    """Count validation issues and fully fresh observations.

    Issue categories can overlap; they are not mutually exclusive.
    """

    query = """
        SELECT
            COUNT(*) AS total_records,

            COUNT(*) FILTER (
                WHERE velocity IS NULL
            ) AS missing_velocity,

            COUNT(*) FILTER (
                WHERE velocity < 0
            ) AS negative_velocity,

            COUNT(*) FILTER (
                WHERE velocity > %s
            ) AS extreme_velocity,

            COUNT(*) FILTER (
                WHERE on_ground IS TRUE
                  AND velocity > %s
            ) AS ground_speed_inconsistency,

            COUNT(*) FILTER (
                WHERE latitude IS NULL
                   OR longitude IS NULL
            ) AS position_unavailable,

            COUNT(*) FILTER (
                WHERE (latitude IS NOT NULL
                       AND latitude NOT BETWEEN -90 AND 90)
                   OR (longitude IS NOT NULL
                       AND longitude NOT BETWEEN -180 AND 180)
            ) AS invalid_position,

            COUNT(*) FILTER (
                WHERE on_ground IS NULL
            ) AS unknown_ground_status,

            COUNT(*) FILTER (
                WHERE time_position IS NULL
            ) AS missing_position_timestamp,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '5 minutes'
            ) AS stale_position_over_5min,

            COUNT(*) FILTER (
                WHERE time_position > observed_at
            ) AS future_position_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NULL
            ) AS missing_contact_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NOT NULL
                  AND observed_at - last_contact > INTERVAL '5 minutes'
            ) AS stale_contact_over_5min,

            COUNT(*) FILTER (
                WHERE last_contact > observed_at
            ) AS future_contact_timestamp,

            COUNT(*) FILTER (
                WHERE velocity BETWEEN 0 AND %s
                  AND on_ground IS NOT NULL
                  AND NOT (
                      on_ground IS TRUE
                      AND velocity > %s
                  )
                  AND latitude BETWEEN -90 AND 90
                  AND longitude BETWEEN -180 AND 180
                  AND time_position IS NOT NULL
                  AND time_position <= observed_at
                  AND observed_at - time_position <= INTERVAL '5 minutes'
                  AND last_contact IS NOT NULL
                  AND last_contact <= observed_at
                  AND observed_at - last_contact <= INTERVAL '5 minutes'
            ) AS fully_fresh_records

        FROM aircraft_observations;
    """

    return fetch_dataframe(
        query,
        (
            EXTREME_VELOCITY_THRESHOLD,
            GROUND_SPEED_REVIEW_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD,
            GROUND_SPEED_REVIEW_THRESHOLD,
        ),
    )
def get_timestamp_quality_summary():
    """Measure position and contact timestamp freshness."""

    query = """
        SELECT
            COUNT(*) AS total_records,

            COUNT(*) FILTER (
                WHERE time_position IS NULL
            ) AS missing_position_timestamp,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '5 minutes'
            ) AS stale_position_over_5min,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '15 minutes'
            ) AS stale_position_over_15min,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND time_position > observed_at
            ) AS future_position_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NULL
            ) AS missing_contact_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NOT NULL
                  AND observed_at - last_contact > INTERVAL '5 minutes'
            ) AS stale_contact_over_5min,

            COUNT(*) FILTER (
                WHERE last_contact IS NOT NULL
                  AND last_contact > observed_at
            ) AS future_contact_timestamp

        FROM aircraft_observations;
    """

    return fetch_dataframe(query)


def get_stale_position_records(limit=20):
    """Find aircraft with the oldest reported positions."""

    query = """
        SELECT
            icao24,
            callsign,
            origin_country,
            observed_at,
            time_position,

            ROUND(
                (
                    EXTRACT(EPOCH FROM
                        (observed_at - time_position)
                    ) / 60
                )::numeric,
                2
            ) AS position_age_minutes,

            latitude,
            longitude,
            velocity AS velocity_ms

        FROM aircraft_observations

        WHERE time_position IS NOT NULL
          AND observed_at - time_position > INTERVAL '5 minutes'

        ORDER BY position_age_minutes DESC
        LIMIT %s;
    """

    return fetch_dataframe(query, (limit,))


def get_validated_flight_statistics():
    """Calculate conservative airborne statistics.

    Velocity statistics:
    - Aircraft must be explicitly marked airborne.
    - Velocity must be between 0 and 400 m/s.

    Altitude statistics:
    - Aircraft must be explicitly marked airborne.
    - Altitude must be available.

    Missing coordinates do not automatically invalidate velocity.
    """

    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND velocity BETWEEN 0 AND %s
            ) AS validated_velocity_records,

            COUNT(DISTINCT icao24) FILTER (
                WHERE on_ground IS FALSE
                  AND velocity BETWEEN 0 AND %s
            ) AS validated_aircraft,

            ROUND(
                AVG(velocity) FILTER (
                    WHERE on_ground IS FALSE
                      AND velocity BETWEEN 0 AND %s
                )::numeric,
                2
            ) AS average_airborne_velocity_ms,

            ROUND(
                MAX(velocity) FILTER (
                    WHERE on_ground IS FALSE
                      AND velocity BETWEEN 0 AND %s
                )::numeric,
                2
            ) AS maximum_airborne_velocity_ms,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND baro_altitude IS NOT NULL
            ) AS airborne_altitude_records,

            ROUND(
                AVG(baro_altitude) FILTER (
                    WHERE on_ground IS FALSE
                      AND baro_altitude IS NOT NULL
                )::numeric,
                2
            ) AS average_airborne_altitude_m,

            ROUND(
                MAX(baro_altitude) FILTER (
                    WHERE on_ground IS FALSE
                      AND baro_altitude IS NOT NULL
                )::numeric,
                2
            ) AS maximum_airborne_altitude_m,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND velocity BETWEEN 0 AND %s
                  AND latitude BETWEEN -90 AND 90
                  AND longitude BETWEEN -180 AND 180
            ) AS airborne_records_with_valid_position

        FROM aircraft_observations;
    """

    return fetch_dataframe(
        query,
        (
            EXTREME_VELOCITY_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD,
            EXTREME_VELOCITY_THRESHOLD
        )
    )

def get_vertical_movement_statistics():
    """Analyze aircraft climbing, descending and level flight."""

    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate > 0
            ) AS climbing_observations,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate < 0
            ) AS descending_observations,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate = 0
            ) AS level_flight_observations,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate IS NULL
            ) AS missing_vertical_rate,

            ROUND(
                AVG(vertical_rate) FILTER (
                    WHERE on_ground IS FALSE
                      AND vertical_rate IS NOT NULL
                )::numeric,
                2
            ) AS average_vertical_rate_ms

        FROM aircraft_observations;
    """

    return fetch_dataframe(query)


def get_suspicious_velocity_records(limit=20):
    """Retrieve unusual velocity records for manual investigation."""

    query = """
        SELECT
            observed_at,
            icao24,
            callsign,
            origin_country,
            velocity AS velocity_ms,
            ROUND((velocity * 3.6)::numeric, 2)
                AS velocity_kmh,
            baro_altitude,
            latitude,
            longitude,
            on_ground,

            CASE
                WHEN on_ground IS TRUE
                     AND velocity > %s
                    THEN 'Ground flag with high velocity'

                WHEN velocity > %s
                    THEN 'Extreme velocity'

                WHEN velocity > %s
                    THEN 'High velocity - review'

                ELSE 'Other'
            END AS review_reason

        FROM aircraft_observations

        WHERE velocity > %s
           OR (
                on_ground IS TRUE
                AND velocity > %s
           )

        ORDER BY velocity DESC
        LIMIT %s;
    """

    params = (
        GROUND_SPEED_REVIEW_THRESHOLD,
        EXTREME_VELOCITY_THRESHOLD,
        VELOCITY_REVIEW_THRESHOLD,
        VELOCITY_REVIEW_THRESHOLD,
        GROUND_SPEED_REVIEW_THRESHOLD,
        limit
    )

    return fetch_dataframe(query, params)

def get_top_aircraft_by_speed(limit=10):
    """Rank aircraft by their highest validated airborne speed."""

    query = """
        SELECT
            icao24,
            MAX(callsign) AS callsign,
            MAX(origin_country) AS origin_country,

            ROUND(MAX(velocity)::numeric, 2)
                AS maximum_speed_ms,

            ROUND((MAX(velocity) * 3.6)::numeric, 2)
                AS maximum_speed_kmh,

            COUNT(*) AS observation_count

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND velocity BETWEEN 0 AND %s

        GROUP BY icao24

        ORDER BY maximum_speed_ms DESC

        LIMIT %s;
    """

    return fetch_dataframe(
        query,
        (EXTREME_VELOCITY_THRESHOLD, limit)
    )


def get_top_aircraft_by_altitude(limit=10):
    """Rank aircraft by their highest recorded airborne altitude."""

    query = """
        SELECT
            icao24,
            MAX(callsign) AS callsign,
            MAX(origin_country) AS origin_country,

            ROUND(MAX(baro_altitude)::numeric, 2)
                AS maximum_altitude_m,

            ROUND((MAX(baro_altitude) * 3.28084)::numeric, 2)
                AS maximum_altitude_ft,

            COUNT(*) AS observation_count

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND baro_altitude >= 0

        GROUP BY icao24

        ORDER BY maximum_altitude_m DESC

        LIMIT %s;
    """

    return fetch_dataframe(query, (limit,))

def get_top_aircraft_by_climb_rate(limit=10):
    """Rank aircraft by their highest recorded climb rate."""

    query = """
        SELECT
            icao24,
            MAX(callsign) AS callsign,
            MAX(origin_country) AS origin_country,

            ROUND(MAX(vertical_rate)::numeric, 2)
                AS maximum_climb_rate_ms,

            COUNT(*) AS observation_count

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND vertical_rate > 0
          AND vertical_rate <= 100

        GROUP BY icao24

        ORDER BY maximum_climb_rate_ms DESC

        LIMIT %s;
    """

    return fetch_dataframe(query, (limit,))

def get_flight_anomaly_summary():
    """Summarize unusual altitude and vertical movement records."""

    query = """
        SELECT
            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND baro_altitude > %s
            ) AS high_altitude_records,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate > %s
            ) AS extreme_climb_records,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND vertical_rate < -%s
            ) AS extreme_descent_records,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND ABS(vertical_rate) > %s
            ) AS extreme_vertical_rate_records,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND (
                      baro_altitude > %s
                      OR ABS(vertical_rate) > %s
                  )
            ) AS total_flagged_records

        FROM aircraft_observations;
    """

    params = (
        ALTITUDE_REVIEW_THRESHOLD,
        VERTICAL_RATE_REVIEW_THRESHOLD,
        VERTICAL_RATE_REVIEW_THRESHOLD,
        VERTICAL_RATE_REVIEW_THRESHOLD,
        ALTITUDE_REVIEW_THRESHOLD,
        VERTICAL_RATE_REVIEW_THRESHOLD
    )

    return fetch_dataframe(query, params)

def get_high_altitude_records(limit=20):
    """Retrieve aircraft records with unusually high reported altitude."""

    query = """
        SELECT
            observed_at,
            icao24,
            callsign,
            origin_country,
            ROUND(baro_altitude::numeric, 2)
                AS altitude_m,
            ROUND((baro_altitude * 3.28084)::numeric, 2)
                AS altitude_ft,
            vertical_rate,
            velocity

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND baro_altitude > %s

        ORDER BY baro_altitude DESC

        LIMIT %s;
    """

    return fetch_dataframe(
        query,
        (ALTITUDE_REVIEW_THRESHOLD, limit)
    )


def get_repeated_altitude_anomalies():
    """Identify aircraft repeatedly exceeding the altitude threshold."""

    query = """
        SELECT
            icao24,
            MAX(callsign) AS callsign,
            MAX(origin_country) AS origin_country,

            COUNT(*) AS flagged_observations,

            ROUND(
                MIN(baro_altitude)::numeric, 2
            ) AS minimum_altitude_m,

            ROUND(
                MAX(baro_altitude)::numeric, 2
            ) AS maximum_altitude_m,

            COUNT(DISTINCT observed_at) AS snapshots_seen

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND baro_altitude > %s

        GROUP BY icao24

        HAVING COUNT(*) > 1

        ORDER BY flagged_observations DESC,
                 maximum_altitude_m DESC;
    """

    return fetch_dataframe(
        query,
        (ALTITUDE_REVIEW_THRESHOLD,)
    )

def get_suspicious_stationary_aircraft():
    """
    Identify repeated high-altitude records with no movement
    and no position information.

    These are review flags, not proof of invalid aircraft data.
    """

    query = """
        SELECT
            icao24,
            MAX(callsign) AS callsign,
            MAX(origin_country) AS origin_country,

            COUNT(*) AS matching_observations,

            COUNT(DISTINCT observed_at)
                AS affected_snapshots,

            ROUND(
                MIN(baro_altitude)::numeric, 2
            ) AS minimum_altitude_m,

            ROUND(
                MAX(baro_altitude)::numeric, 2
            ) AS maximum_altitude_m,

            MIN(last_contact) AS first_contact,
            MAX(last_contact) AS last_contact

        FROM aircraft_observations

        WHERE on_ground IS FALSE
          AND velocity = 0
          AND vertical_rate = 0
          AND latitude IS NULL
          AND longitude IS NULL
          AND time_position IS NULL
          AND baro_altitude > %s

        GROUP BY icao24

        ORDER BY matching_observations DESC;
    """

    return fetch_dataframe(
        query,
        (ALTITUDE_REVIEW_THRESHOLD,)
    )

def get_unified_quality_report():
    """
    Generate one consolidated AeroPulse data-quality report.

    Warning categories may overlap. Counts are not additive.
    """

    query = """
        SELECT
            COUNT(*) AS total_observations,

            COUNT(*) FILTER (
                WHERE velocity IS NULL
            ) AS missing_velocity,

            COUNT(*) FILTER (
                WHERE baro_altitude IS NULL
            ) AS missing_altitude,

            COUNT(*) FILTER (
                WHERE latitude IS NULL
                   OR longitude IS NULL
            ) AS missing_coordinates,

            COUNT(*) FILTER (
                WHERE (latitude IS NOT NULL
                       AND latitude NOT BETWEEN -90 AND 90)
                   OR (longitude IS NOT NULL
                       AND longitude NOT BETWEEN -180 AND 180)
            ) AS invalid_coordinates,

            COUNT(*) FILTER (
                WHERE on_ground IS NULL
            ) AS unknown_ground_status,

            COUNT(*) FILTER (
                WHERE velocity < 0
            ) AS negative_velocity,

            COUNT(*) FILTER (
                WHERE velocity > %s
            ) AS velocity_above_300,

            COUNT(*) FILTER (
                WHERE velocity > %s
            ) AS velocity_above_400,

            COUNT(*) FILTER (
                WHERE on_ground IS TRUE
                  AND velocity > %s
            ) AS ground_speed_inconsistencies,

            COUNT(*) FILTER (
                WHERE time_position IS NULL
            ) AS missing_position_timestamp,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '5 minutes'
            ) AS stale_position_over_5min,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '15 minutes'
            ) AS stale_position_over_15min,

            COUNT(*) FILTER (
                WHERE time_position > observed_at
            ) AS future_position_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NULL
            ) AS missing_contact_timestamp,

            COUNT(*) FILTER (
                WHERE last_contact IS NOT NULL
                  AND observed_at - last_contact > INTERVAL '5 minutes'
            ) AS stale_contact_over_5min,

            COUNT(*) FILTER (
                WHERE last_contact > observed_at
            ) AS future_contact_timestamp,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND baro_altitude > %s
            ) AS high_altitude_records,

            COUNT(*) FILTER (
                WHERE on_ground IS FALSE
                  AND ABS(vertical_rate) > %s
            ) AS extreme_vertical_rate_records,

            COUNT(*) FILTER (
                WHERE velocity BETWEEN 0 AND %s
                  AND on_ground IS NOT NULL
                  AND NOT (
                      on_ground IS TRUE
                      AND velocity > %s
                  )
                  AND latitude BETWEEN -90 AND 90
                  AND longitude BETWEEN -180 AND 180
                  AND time_position IS NOT NULL
                  AND time_position <= observed_at
                  AND observed_at - time_position <= INTERVAL '5 minutes'
                  AND last_contact IS NOT NULL
                  AND last_contact <= observed_at
                  AND observed_at - last_contact <= INTERVAL '5 minutes'
            ) AS fully_fresh_records

        FROM aircraft_observations;
    """

    params = (
        VELOCITY_REVIEW_THRESHOLD,
        EXTREME_VELOCITY_THRESHOLD,
        GROUND_SPEED_REVIEW_THRESHOLD,
        ALTITUDE_REVIEW_THRESHOLD,
        VERTICAL_RATE_REVIEW_THRESHOLD,
        EXTREME_VELOCITY_THRESHOLD,
        GROUND_SPEED_REVIEW_THRESHOLD
    )

    report = fetch_dataframe(query, params)

    stationary = get_suspicious_stationary_aircraft()

    report["suspicious_stationary_aircraft"] = len(stationary)

    report["stationary_matching_observations"] = (
        stationary["matching_observations"].sum()
        if not stationary.empty else 0
    )

    return report

def get_snapshot_quality_trends():
    """
    Track data quality metrics across historical snapshots.
    """

    query = """
        SELECT
            observed_at,

            COUNT(*) AS total_observations,

            COUNT(*) FILTER (
                WHERE latitude IS NULL
                   OR longitude IS NULL
            ) AS missing_position_records,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE latitude IS NULL
                       OR longitude IS NULL
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS missing_position_percentage,

            COUNT(*) FILTER (
                WHERE time_position IS NOT NULL
                  AND observed_at - time_position > INTERVAL '5 minutes'
            ) AS stale_position_records,

            ROUND(
                100.0 * COUNT(*) FILTER (
                    WHERE time_position IS NOT NULL
                      AND observed_at - time_position > INTERVAL '5 minutes'
                ) / NULLIF(COUNT(*), 0),
                2
            ) AS stale_position_percentage

        FROM aircraft_observations

        GROUP BY observed_at

        ORDER BY observed_at ASC;
    """

    return fetch_dataframe(query)


def get_collection_interval_analysis():
    """
    Analyze time gaps between historical collection snapshots.
    """

    query = """
        WITH snapshot_intervals AS (
            SELECT
                observed_at,
                LAG(observed_at) OVER (
                    ORDER BY observed_at
                ) AS previous_snapshot
            FROM (
                SELECT DISTINCT observed_at
                FROM aircraft_observations
            ) snapshots
        )

        SELECT
            observed_at,
            previous_snapshot,

            ROUND(
                EXTRACT(
                    EPOCH FROM (observed_at - previous_snapshot)
                )::numeric / 60,
                2
            ) AS interval_minutes

        FROM snapshot_intervals

        WHERE previous_snapshot IS NOT NULL

        ORDER BY observed_at;
    """

    return fetch_dataframe(query)

def get_collection_reliability_summary():
    """Summarize historical collection timing consistency."""

    query = """
        WITH intervals AS (
            SELECT
                EXTRACT(
                    EPOCH FROM (
                        observed_at - LAG(observed_at) OVER (
                            ORDER BY observed_at
                        )
                    )
                ) / 60.0 AS interval_minutes
            FROM (
                SELECT DISTINCT observed_at
                FROM aircraft_observations
            ) snapshots
        )

        SELECT
            COUNT(*) AS measured_intervals,

            ROUND(
                AVG(interval_minutes)::numeric, 2
            ) AS average_interval_minutes,

            ROUND(
                MIN(interval_minutes)::numeric, 2
            ) AS shortest_interval_minutes,

            ROUND(
                MAX(interval_minutes)::numeric, 2
            ) AS longest_interval_minutes,

            COUNT(*) FILTER (
                WHERE interval_minutes BETWEEN 14 AND 16
            ) AS intervals_within_target,

            COUNT(*) FILTER (
                WHERE interval_minutes > 20
            ) AS intervals_over_20_minutes

        FROM intervals
        WHERE interval_minutes IS NOT NULL;
    """

    return fetch_dataframe(query)


if __name__ == "__main__":

    print()
    print("===== AEROPULSE ANALYTICS ENGINE =====")

    print()
    print("1. OVERVIEW METRICS")
    print(get_overview_metrics().to_string(index=False))

    print()
    print("2. SNAPSHOT HISTORY")
    print(get_snapshot_history().to_string(index=False))

    print()
    print("3. TOP 10 COUNTRIES")
    print(get_country_distribution().to_string(index=False))

    print()
    print("4. RAW FLIGHT STATISTICS")
    print(get_flight_statistics().to_string(index=False))

    print()
    print("5. DATA QUALITY SUMMARY")
    print(get_data_quality_summary().to_string(index=False))

    print()
    print("6. VALIDATION SUMMARY")
    print(get_validation_summary().to_string(index=False))

    print()
    print("7. VALIDATED AIRBORNE STATISTICS")
    print(get_validated_flight_statistics().to_string(index=False))

    print()
    print("8. SUSPICIOUS VELOCITY RECORDS")
    print(get_suspicious_velocity_records().to_string(index=False))
    print()
    print("9. TIMESTAMP QUALITY SUMMARY")
    print(get_timestamp_quality_summary().to_string(index=False))

    print()
    print("10. STALE POSITION RECORDS")
    print(get_stale_position_records().to_string(index=False))

    print()
    print("===== ANALYSIS COMPLETED =====")
