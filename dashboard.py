import html
from datetime import datetime, timezone

import folium
import numpy as np
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from folium.plugins import MarkerCluster
from streamlit_autorefresh import st_autorefresh
from streamlit_folium import st_folium
from database import get_connection
from analytics import (
    get_overview_metrics,
    get_snapshot_history,
    get_country_distribution,
    get_validated_flight_statistics,
    get_flight_behavior,
    get_vertical_movement_statistics,
    get_unified_quality_report,
    get_timestamp_quality_summary,
    get_snapshot_quality_trends,
    get_collection_interval_analysis,
    get_collection_reliability_summary,
    get_top_aircraft_by_speed,
    get_top_aircraft_by_altitude,
    get_top_aircraft_by_climb_rate,
    get_flight_anomaly_summary,
    get_suspicious_velocity_records,
    get_high_altitude_records,
    get_repeated_altitude_anomalies,
    get_suspicious_stationary_aircraft,
    get_stale_position_records,
)

from monitoring import (
    get_collection_monitoring_summary,
    get_collection_run_history,
)


# ============================================================
# AEROPULSE v0.7.2
# GLOBAL AVIATION INTELLIGENCE
# Figma-inspired light dashboard redesign
# ============================================================

st.set_page_config(
    page_title="AeroPulse | Aviation Intelligence",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)



@st.cache_data(ttl=300, show_spinner=False)
def load_historical_traffic():
    return {
        "overview": get_overview_metrics(),
        "snapshots": get_snapshot_history(),
        "countries": get_country_distribution(limit=15),
        "quality_trends": get_snapshot_quality_trends(),
        "intervals": get_collection_interval_analysis(),
        "reliability": get_collection_reliability_summary(),
    }


@st.cache_data(ttl=300, show_spinner=False)
def load_historical_performance():
    return {
        "validated": get_validated_flight_statistics(),
        "behavior": get_flight_behavior(),
        "vertical": get_vertical_movement_statistics(),
        "speed": get_top_aircraft_by_speed(limit=10),
        "altitude": get_top_aircraft_by_altitude(limit=10),
        "climb": get_top_aircraft_by_climb_rate(limit=10),
    }


@st.cache_data(ttl=300, show_spinner=False)
def load_historical_quality():
    return {
        "report": get_unified_quality_report(),
        "timestamps": get_timestamp_quality_summary(),
        "trends": get_snapshot_quality_trends(),
    }


@st.cache_data(ttl=300, show_spinner=False)
def load_historical_anomalies():
    return {
        "summary": get_flight_anomaly_summary(),
        "velocity": get_suspicious_velocity_records(limit=20),
        "altitude": get_high_altitude_records(limit=20),
        "repeated_altitude": get_repeated_altitude_anomalies(),
        "stationary": get_suspicious_stationary_aircraft(),
        "stale_positions": get_stale_position_records(limit=20),
    }


def render_aeropulse_table(data, width="stretch", hide_index=True, height=None):
    """Render a consistent light table with AeroPulse lavender styling."""
    if data is None:
        st.info("No records available.")
        return

    styled = data.style.set_table_styles([
        {
            "selector": "th",
            "props": [
                ("background-color", "#eee9ff"),
                ("color", "#6042d1"),
                ("font-weight", "700"),
                ("border-bottom", "1px solid #ddd6fe"),
                ("font-family", "DM Sans, sans-serif"),
                ("padding", "10px 12px"),
            ],
        },
        {
            "selector": "td",
            "props": [
                ("background-color", "#ffffff"),
                ("color", "#35334f"),
                ("border-bottom", "1px solid #f0eef8"),
                ("font-family", "DM Sans, sans-serif"),
                ("padding", "9px 12px"),
            ],
        },
        {
            "selector": "tbody tr:nth-child(even) td",
            "props": [("background-color", "#faf9ff")],
        },
        {
            "selector": "table",
            "props": [
                ("border-collapse", "separate"),
                ("border-spacing", "0"),
                ("border", "1px solid #eceaf5"),
                ("border-radius", "12px"),
                ("overflow", "hidden"),
            ],
        },
    ])
    if hide_index:
        styled = styled.hide(axis="index")

    # Streamlit versions differ on whether height=None is accepted.
    # Omit the height argument unless the caller explicitly supplies one.
    dataframe_options = {"width": width}
    if height is not None:
        dataframe_options["height"] = height
    st.dataframe(styled, **dataframe_options)


API_URL = "https://opensky-network.org/api/states/all"
DASHBOARD_REFRESH_MS = 15_000
API_CACHE_SECONDS = 900
MAX_MAP_AIRCRAFT = 500

COLUMNS = [
    "icao24",
    "callsign",
    "origin_country",
    "time_position",
    "last_contact",
    "longitude",
    "latitude",
    "baro_altitude",
    "on_ground",
    "velocity",
    "true_track",
    "vertical_rate",
    "sensors",
    "geo_altitude",
    "squawk",
    "spi",
    "position_source",
]


# ============================================================
# THEME
# ============================================================

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

    :root {
        --ink: #20213a;
        --muted: #85869d;
        --purple: #7657e8;
        --purple-dark: #6042d1;
        --lavender: #f3f0ff;
        --line: #eceaf5;
        --surface: #ffffff;
        --canvas: #f7f7fc;
    }

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }

    .stApp {
        background: var(--canvas);
        color: var(--ink);
    }

    [data-testid="stHeader"] {
        background: rgba(247,247,252,0.88);
    }

    [data-testid="stSidebar"] {
        background: #ffffff;
        border-right: 1px solid #eeedf5;
    }

    [data-testid="stSidebar"] > div:first-child {
        padding-top: 1.4rem;
    }

    h1, h2, h3, h4, p, label {
        color: var(--ink);
    }

    h1 {
        font-size: 2rem !important;
        font-weight: 800 !important;
        letter-spacing: -0.8px;
    }

    h2 {
        font-size: 1.35rem !important;
        font-weight: 750 !important;
        letter-spacing: -0.3px;
    }

    h3 {
        font-size: 1.05rem !important;
        font-weight: 700 !important;
    }

    [data-testid="stMetric"] {
        background: #ffffff;
        border: 1px solid var(--line);
        border-radius: 17px;
        padding: 18px 20px;
        box-shadow: 0 4px 18px rgba(39, 34, 83, 0.035);
        min-height: 122px;
    }

    [data-testid="stMetricLabel"] {
        color: #85869d !important;
        font-weight: 600;
        font-size: 0.82rem;
    }

    [data-testid="stMetricValue"] {
        color: #252342 !important;
        font-size: 1.85rem;
        font-weight: 800;
    }

    [data-testid="stMetricDelta"] {
        font-size: 0.75rem;
    }

    div[data-testid="stVerticalBlock"] > div:has(> .hero-panel) {
        margin-bottom: 1rem;
    }

    .brand-lockup {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 4px 2px 22px 2px;
    }

    .brand-mark {
        width: 42px;
        height: 42px;
        border-radius: 13px;
        background: linear-gradient(135deg, #8c73f2, #6548d8);
        display: flex;
        align-items: center;
        justify-content: center;
        color: white;
        font-size: 22px;
        box-shadow: 0 7px 16px rgba(111, 82, 220, 0.25);
    }

    .brand-name {
        font-size: 21px;
        font-weight: 800;
        color: #252342;
        letter-spacing: -0.6px;
    }

    .brand-caption {
        color: #9998ad;
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 1.5px;
        margin-top: -3px;
    }

    .eyebrow {
        color: #8d7be0;
        font-size: 0.72rem;
        letter-spacing: 1.6px;
        font-weight: 800;
        text-transform: uppercase;
        margin-bottom: 7px;
    }

    .hero-panel {
        position: relative;
        overflow: hidden;
        background: linear-gradient(115deg, #7052df 0%, #896ce9 58%, #a28cf0 100%);
        border-radius: 22px;
        padding: 27px 30px;
        color: white;
        min-height: 170px;
        box-shadow: 0 12px 28px rgba(112, 82, 223, 0.18);
    }

    .hero-panel:after {
        content: "";
        position: absolute;
        width: 300px;
        height: 300px;
        border: 1px solid rgba(255,255,255,0.16);
        border-radius: 50%;
        right: -65px;
        top: -155px;
        box-shadow: 0 0 0 25px rgba(255,255,255,0.045),
                    0 0 0 55px rgba(255,255,255,0.035);
    }

    .hero-title {
        color: #ffffff !important;
        font-size: 1.75rem;
        font-weight: 800;
        margin: 0 0 8px 0;
        letter-spacing: -0.5px;
    }

    .hero-copy {
        color: rgba(255,255,255,0.82) !important;
        font-size: 0.91rem;
        max-width: 600px;
        margin: 0;
    }

    .hero-chip {
        display: inline-block;
        margin-top: 17px;
        border: 1px solid rgba(255,255,255,0.3);
        background: rgba(255,255,255,0.12);
        border-radius: 30px;
        padding: 5px 11px;
        color: white;
        font-size: 0.72rem;
        font-weight: 700;
    }

    .section-note {
        color: #8b8ba1;
        font-size: 0.83rem;
        margin-top: -8px;
        margin-bottom: 14px;
    }

    .panel-heading {
        font-size: 1rem;
        color: #282644;
        font-weight: 750;
        margin-bottom: 3px;
    }

    .panel-subtitle {
        color: #9695a9;
        font-size: 0.77rem;
        margin-bottom: 12px;
    }

    .status-pill {
        display: inline-block;
        border-radius: 20px;
        padding: 5px 10px;
        background: #f0edff;
        color: #7055d8;
        font-size: 0.72rem;
        font-weight: 700;
    }

    .small-muted {
        color: #9998ad;
        font-size: 0.78rem;
    }

    div.stButton > button {
        border-radius: 11px;
        border: 1px solid #e7e3f8;
        background: #ffffff;
        color: #674bd2;
        font-weight: 700;
        min-height: 42px;
    }

    div.stButton > button:hover {
        border-color: #7657e8;
        color: #6042d1;
        background: #f8f6ff;
    }

    div.stDownloadButton > button {
        background: #7657e8;
        color: white;
        border: 0;
        border-radius: 11px;
        min-height: 43px;
        font-weight: 700;
    }

    div.stDownloadButton > button:hover {
        background: #6042d1;
        color: white;
    }

    [data-testid="stDataFrame"] {
        border: 1px solid #e8e3f5;
        border-radius: 14px;
        overflow: hidden;
        background: #ffffff;
        box-shadow: 0 4px 16px rgba(49, 39, 100, .035);
    }

    [data-testid="stDataFrame"] iframe {
        background: #ffffff;
    }

    [data-testid="stTextInput"] input {
        border-radius: 11px;
        border-color: #e7e5f0;
        background: white;
    }

    [data-testid="stSelectbox"] > div > div {
        border-radius: 10px;
    }

    /* Workspace navigation */
    [data-testid="stSidebar"] [role="radiogroup"] {
        gap: 8px;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label {
        background: #faf9ff;
        border: 1px solid #f0edfa;
        border-radius: 12px;
        padding: 12px 14px;
        color: #514d70 !important;
        font-family: 'DM Sans', sans-serif;
        font-size: 0.92rem;
        font-weight: 800 !important;
        letter-spacing: -0.15px;
        transition: all .18s ease;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label p {
        font-weight: 800 !important;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:hover {
        background: #f1edff;
        border-color: #dcd3ff;
    }
    [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
        background: #eee9ff;
        border-color: #d9ceff;
        color: #6042d1 !important;
        box-shadow: 0 3px 10px rgba(96, 66, 209, 0.08);
    }

    /* Custom chart cards */
    .chart-card {
        background: #ffffff;
        border: 1px solid #eae7f4;
        border-radius: 19px;
        padding: 21px 22px 19px;
        min-height: 100%;
        box-shadow: 0 7px 24px rgba(49, 39, 100, .045);
    }
    .chart-title {
        color: #292644;
        font-size: 1rem;
        font-weight: 800;
        margin: 0 0 4px;
    }
    .chart-subtitle {
        color: #85839d;
        font-size: .77rem;
        margin: 0 0 19px;
    }
    .bar-row {
        display: grid;
        grid-template-columns: minmax(86px, 1fr) minmax(90px, 2.2fr) 48px;
        align-items: center;
        gap: 10px;
        margin: 13px 0;
    }
    .bar-label {
        color: #55516f;
        font-size: .78rem;
        font-weight: 650;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .bar-track {
        height: 10px;
        background: #f0eef8;
        border-radius: 20px;
        overflow: hidden;
    }
    .bar-fill {
        height: 100%;
        border-radius: 20px;
        background: linear-gradient(90deg, #7657e8, #ad98ff);
    }
    .bar-value {
        color: #373252;
        text-align: right;
        font-size: .78rem;
        font-weight: 800;
        font-variant-numeric: tabular-nums;
    }
    .chart-empty {
        color: #77748f;
        background: #f8f7fc;
        border-radius: 12px;
        padding: 18px;
        font-size: .85rem;
    }

    /* High-contrast data collection cards */
    .connection-card {
        background: linear-gradient(135deg, #ffffff, #f7f4ff);
        border: 1px solid #e6e0fb;
        border-radius: 16px;
        padding: 16px 18px;
        box-shadow: 0 5px 18px rgba(56, 43, 111, .04);
        min-height: 88px;
    }
    .connection-label {
        color: #77718f !important;
        font-size: .72rem;
        font-weight: 800;
        letter-spacing: .7px;
        text-transform: uppercase;
        margin-bottom: 7px;
    }
    .connection-value {
        color: #30294f !important;
        font-size: .91rem;
        font-weight: 750;
        line-height: 1.45;
        overflow-wrap: anywhere;
    }
    .radar-toolbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 10px;
        background: #ffffff;
        border: 1px solid #eae7f4;
        border-radius: 14px;
        padding: 12px 16px;
        margin: 12px 0 14px;
    }
    .radar-toolbar-title {
        color: #30294f;
        font-size: .84rem;
        font-weight: 800;
    }
    .radar-legend {
        display: flex;
        align-items: center;
        gap: 15px;
        color: #696580;
        font-size: .75rem;
        font-weight: 650;
    }
    .legend-dot {
        display: inline-block;
        width: 9px;
        height: 9px;
        border-radius: 50%;
        margin-right: 5px;
    }

    hr {
        border-color: #eceaf5;
    }

    footer {visibility: hidden;}
    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# DATA INGESTION
# ============================================================

@st.cache_data(ttl=60, show_spinner=False)
def fetch_global_flights():
    """Load the latest aircraft snapshot from Neon PostgreSQL."""

    query = """
        SELECT
            icao24, callsign, origin_country, time_position,
            last_contact, longitude, latitude, baro_altitude,
            on_ground, velocity, true_track, vertical_rate,
            sensors, geo_altitude, squawk, spi, position_source
        FROM aircraft_observations
        WHERE observed_at = %s
    """

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT MAX(observed_at) FROM aircraft_observations"
            )
            latest_snapshot = cur.fetchone()[0]

            if latest_snapshot is None:
                return (
                    pd.DataFrame(columns=COLUMNS),
                    None,
                    datetime.now(timezone.utc),
                )

            cur.execute(query, (latest_snapshot,))
            records = cur.fetchall()

    flights = pd.DataFrame(records, columns=COLUMNS)
    fetched_at = datetime.now(timezone.utc)
    api_timestamp = int(latest_snapshot.timestamp())

    if flights.empty:
        return flights, api_timestamp, fetched_at

    flights["callsign"] = flights["callsign"].fillna("").astype(str).str.strip()
    flights["origin_country"] = flights["origin_country"].fillna("Unknown").astype(str)
    flights["icao24"] = flights["icao24"].fillna("").astype(str).str.lower()

    numeric_columns = [
        "longitude", "latitude", "baro_altitude", "geo_altitude",
        "velocity", "true_track", "vertical_rate",
    ]

    for column in numeric_columns:
        flights[column] = pd.to_numeric(flights[column], errors="coerce")

    flights = flights.dropna(subset=["latitude", "longitude"]).copy()
    flights = flights[
        flights["latitude"].between(-90, 90)
        & flights["longitude"].between(-180, 180)
    ].copy()

    def normalize_ground(value):
        if value is None or pd.isna(value):
            return pd.NA
        if isinstance(value, (bool, np.bool_)):
            return bool(value)
        if isinstance(value, (int, np.integer, float, np.floating)) and value in (0, 1):
            return bool(value)
        if isinstance(value, str):
            normalized = value.strip().casefold()
            if normalized in {"true", "1", "yes"}:
                return True
            if normalized in {"false", "0", "no"}:
                return False
        return pd.NA

    flights["on_ground"] = flights["on_ground"].map(normalize_ground).astype("boolean")

    return flights, api_timestamp, fetched_at


@st.cache_data(ttl=60, show_spinner=False)
def fetch_global_flights_safe():
    try:
        flights, api_timestamp, fetched_at = (
            fetch_global_flights()
        )

        return flights, api_timestamp, fetched_at, None

    except requests.exceptions.HTTPError as error:
        message = f"OpenSky API HTTP error: {error}"

    except requests.exceptions.RequestException as error:
        message = f"Network connection failed: {error}"

    except (ValueError, KeyError) as error:
        message = f"Data processing error: {error}"

    except Exception as error:
        message = f"Unexpected error: {error}"

    return (
        pd.DataFrame(columns=COLUMNS),
        None,
        None,
        message,
    )
def aircraft_status(value):
    if pd.isna(value):
        return "Unknown"

    if value is True:
        return "On Ground"

    if value is False:
        return "Airborne"

    return "Unknown"
def format_number(value, suffix="", decimals=0):
    if pd.isna(value):
        return "N/A"
    return f"{value:,.{decimals}f}{suffix}"


def safe_text(value):
    if pd.isna(value) or value == "":
        return "Unavailable"
    return html.escape(str(value))


def render_bar_chart(title, subtitle, values, max_items=10, colors=None):
    """Render a compact, theme-matched horizontal bar chart without extra packages."""
    items = [(str(label), int(value)) for label, value in values.items()]
    items = items[:max_items]
    maximum = max((value for _, value in items), default=0)
    if not items or maximum <= 0:
        body = '<div class="chart-empty">No values are available for this snapshot.</div>'
    else:
        rows = []
        palette = colors or []
        for index, (label, value) in enumerate(items):
            width = max(0, min(100, (value / maximum) * 100))
            fill = palette[index % len(palette)] if palette else "linear-gradient(90deg,#7657e8,#ad98ff)"
            if fill.startswith("#"):
                fill = f"linear-gradient(90deg,{fill},#b7a7ff)"
            rows.append(
                '<div class="bar-row">'
                f'<div class="bar-label" title="{html.escape(label, quote=True)}">{html.escape(label)}</div>'
                '<div class="bar-track">'
                f'<div class="bar-fill" style="width:{width:.1f}%;background:{fill};"></div>'
                '</div>'
                f'<div class="bar-value">{value:,}</div>'
                '</div>'
            )
        body = "".join(rows)
    st.markdown(
        '<div class="chart-card">'
        f'<div class="chart-title">{html.escape(title)}</div>'
        f'<div class="chart-subtitle">{html.escape(subtitle)}</div>'
        f'{body}'
        '</div>',
        unsafe_allow_html=True,
    )


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

with st.sidebar:
    st.markdown(
        """
        <div class="brand-lockup">
            <div class="brand-mark">✈</div>
            <div>
                <div class="brand-name">AeroPulse</div>
                <div class="brand-caption">AVIATION INTELLIGENCE</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="eyebrow">WORKSPACE</div>',
        unsafe_allow_html=True,
    )
    workspace_options = {
        "Overview": "Overview",
        "Live Radar": "Live Radar",
        "Analytics": "Analytics",
        "Aircraft": "Aircraft",
    }
    selected_workspace = st.radio(
        "Navigation",
        list(workspace_options.keys()),
        label_visibility="collapsed",
    )
    page = workspace_options[selected_workspace]

    st.divider()
    st.markdown(
        '<div class="eyebrow">DATA CONNECTION</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<span class="status-pill">● OpenSky Network</span>',
        unsafe_allow_html=True,
    )
    st.caption("Global state-vector observations")
    st.caption("Dashboard refresh · 15 seconds")
    st.caption("API cache · 15 minutes")
    st.divider()
    st.caption("AeroPulse v0.7.2")
    st.caption("Built for aviation exploration")


# ============================================================
# TOP HEADER AND REFRESH
# ============================================================

header_left, header_right = st.columns([5, 1])
with header_left:
    st.markdown('<div class="eyebrow">GLOBAL FLIGHT OPERATIONS</div>', unsafe_allow_html=True)
    st.title("Aviation Intelligence")
with header_right:
    st.write("")

if st.button("↻  Refresh data", width="stretch"):
    fetch_global_flights.clear()
    fetch_global_flights_safe.clear()
    st.rerun()


# Avoid rebuilding a heavy interactive map every 15 seconds. The radar page
# remains stable until the user manually refreshes the data.
if page != "Live Radar":
    st_autorefresh(interval=DASHBOARD_REFRESH_MS, key="aeropulse_v072_refresh")


# ============================================================
# FETCH AND VALIDATE
# ============================================================

with st.spinner("Connecting to OpenSky Network..."):
    (
        flights,
        api_timestamp,
        fetched_at,
        api_error,
    ) = fetch_global_flights_safe()


if api_error:
    st.warning(
        f"Live flight data is temporarily unavailable. {api_error}"
    )


missing_columns = [
    column for column in COLUMNS
    if column not in flights.columns
]

if missing_columns:
    st.error(
        f"Missing aircraft columns: {missing_columns}"
    )
    st.stop()


if flights.empty and not api_error:
    st.warning(
        "No aircraft with valid position data was returned by OpenSky."
    )


# ============================================================
# SHARED METRICS
# ============================================================

total_aircraft = len(flights)

airborne = int(
    flights["on_ground"].eq(False).sum()
)

grounded = int(
    flights["on_ground"].eq(True).sum()
)

unknown_status = (
    total_aircraft - airborne - grounded
)

countries = int(
    flights["origin_country"].nunique()
)

avg_altitude = flights["baro_altitude"].mean()
avg_speed = flights["velocity"].mean()


snapshot_text = (
    datetime.fromtimestamp(
        api_timestamp,
        tz=timezone.utc
    ).strftime("%d %b %Y · %H:%M:%S UTC")
    if api_timestamp
    else "Unavailable"
)


fetch_text = (
    fetched_at.strftime("%d %b %Y · %H:%M:%S UTC")
    if fetched_at is not None
    else "Unavailable"
)

# ============================================================
# SHARED METRICS
# ============================================================

total_aircraft = len(flights)
airborne = int(flights["on_ground"].eq(False).sum())
grounded = int(flights["on_ground"].eq(True).sum())
unknown_status = total_aircraft - airborne - grounded
countries = int(flights["origin_country"].nunique())
avg_altitude = flights["baro_altitude"].mean()
avg_speed = flights["velocity"].mean()

snapshot_text = (
    datetime.fromtimestamp(api_timestamp, tz=timezone.utc).strftime("%d %b %Y · %H:%M:%S UTC")
    if api_timestamp
    else "Unavailable"
)
fetch_text = (
    fetched_at.strftime("%d %b %Y · %H:%M:%S UTC")
    if fetched_at is not None
    else "Unavailable"
)

# ============================================================
# OVERVIEW PAGE
# ============================================================

if page == "Overview":
    st.markdown(
        f"""
        <div class="hero-panel">
            <div class="eyebrow" style="color:#e1d9ff;">LIVE GLOBAL SNAPSHOT</div>
            <div class="hero-title">The world in motion.</div>
            <p class="hero-copy">
                Monitor aircraft positions around the globe with live state-vector
                observations from the OpenSky Network.
            </p>
            <span class="hero-chip">● DATA SNAPSHOT AVAILABLE</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    st.subheader("Global flight overview")
    st.markdown(
        '<div class="section-note">A quick view of aircraft currently reporting valid positions.</div>',
        unsafe_allow_html=True,
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Aircraft tracked", f"{total_aircraft:,}", help="Aircraft with valid latitude and longitude.")
    k2.metric("Airborne", f"{airborne:,}")
    k3.metric("On ground", f"{grounded:,}")
    k4.metric("Countries", f"{countries:,}")

    k5, k6, k7 = st.columns(3)
    k5.metric("Average altitude", format_number(avg_altitude, " m"))
    k6.metric("Average speed", format_number(avg_speed, " m/s", 1))
    k7.metric("Unknown status", f"{unknown_status:,}")

    st.write("")
    left, right = st.columns([1.35, 1], gap="large")
    with left:
        country_counts = flights["origin_country"].value_counts().head(10)
        render_bar_chart(
            "Aircraft by origin country",
            "Top 10 countries represented in this snapshot",
            country_counts,
            max_items=10,
        )

    with right:
        status_counts = pd.Series(
            {"Airborne": airborne, "On ground": grounded, "Unknown": unknown_status}
        )
        render_bar_chart(
            "Aircraft status",
            "Reported ground state in the current snapshot",
            status_counts,
            max_items=3,
            colors=["#7657e8", "#38a88a", "#a4a1b5"],
        )

    st.write("")
    st.markdown('<div class="panel-heading">Latest data connection</div>', unsafe_allow_html=True)
    info1, info2 = st.columns(2, gap="large")
    with info1:
        st.markdown(
            '<div class="connection-card">'
            '<div class="connection-label">OpenSky API snapshot</div>'
            f'<div class="connection-value">{html.escape(snapshot_text)}</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    with info2:
        st.markdown(
            '<div class="connection-card">'
            '<div class="connection-label">Last data fetch</div>'
            f'<div class="connection-value">{html.escape(fetch_text)}</div>'
            '</div>',
            unsafe_allow_html=True,
        )
    st.caption("The dashboard refreshes every 15 seconds. OpenSky responses are cached for 15 minutes to avoid excessive requests.")

# ============================================================
# LIVE RADAR PAGE
# ============================================================

elif page == "Live Radar":
    st.subheader("Worldwide aircraft radar")
    st.markdown(
        '<div class="section-note">Aircraft with valid coordinates from the current OpenSky snapshot.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="radar-toolbar">'
        '<div class="radar-toolbar-title">GLOBAL RADAR · LIVE POSITION FEED</div>'
        '<div class="radar-legend">'
        '<span><i class="legend-dot" style="background:#7657e8;"></i>Airborne</span>'
        '<span><i class="legend-dot" style="background:#a3a1b2;"></i>Ground / unknown</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    map_flights = flights.head(MAX_MAP_AIRCRAFT)
    flight_map = folium.Map(
        location=[20, 0],
        zoom_start=2,
        tiles="OpenStreetMap",
        control_scale=True,
    )
    marker_cluster = MarkerCluster().add_to(flight_map)

    for _, aircraft in map_flights.iterrows():
        lat = float(aircraft["latitude"])
        lon = float(aircraft["longitude"])
        callsign = safe_text(aircraft["callsign"]) if aircraft["callsign"] else "Unknown"
        country = safe_text(aircraft["origin_country"])
        icao = safe_text(aircraft["icao24"])
        altitude = format_number(aircraft["baro_altitude"], " m")
        speed = format_number(aircraft["velocity"], " m/s", 1)
        heading = format_number(aircraft["true_track"], "°")
        status = aircraft_status(aircraft["on_ground"])

        popup_html = f"""
        <div style="width:225px;font-family:Arial,sans-serif;font-size:12px;line-height:1.7;">
            <b style="font-size:14px;">{callsign}</b><br>
            <b>ICAO24:</b> {icao}<br>
            <b>Country:</b> {country}<br>
            <b>Status:</b> {status}<br>
            <b>Altitude:</b> {altitude}<br>
            <b>Speed:</b> {speed}<br>
            <b>Heading:</b> {heading}
        </div>
        """

        marker_color = "#7657e8" if status == "Airborne" else "#a3a1b2"
        folium.CircleMarker(
            location=[lat, lon],
            radius=3.5,
            color=marker_color,
            fill=True,
            fill_color=marker_color,
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=callsign,
        ).add_to(marker_cluster)

    st_folium(
        flight_map,
        width="stretch",
        height=610,
        returned_objects=[],
        key="aeropulse_global_map",
    )
    st.caption(f"Displaying {len(map_flights):,} map markers out of {total_aircraft:,} aircraft with valid positions.")
    if total_aircraft > MAX_MAP_AIRCRAFT:
        st.info(f"The map is capped at {MAX_MAP_AIRCRAFT:,} aircraft for faster browser rendering. The aircraft table and CSV contain the full returned dataset.")

# ============================================================
# ANALYTICS PAGE
# ============================================================

elif page == "Analytics":
    st.subheader("Aviation analytics")
    st.markdown(
        '<div class="section-note">Distribution and summary statistics from the current snapshot. No historical trend is fabricated.</div>',
        unsafe_allow_html=True,
    )

    a1, a2, a3 = st.columns(3)
    a1.metric("Countries represented", f"{countries:,}")
    a2.metric("Mean altitude", format_number(avg_altitude, " m"))
    a3.metric("Mean speed", format_number(avg_speed, " m/s", 1))

    st.write("")
    left, right = st.columns(2, gap="large")

    with left:
        render_bar_chart(
            "Aircraft by origin country",
            "Top 15 origin countries in this snapshot",
            flights["origin_country"].value_counts().head(15),
            max_items=15,
        )

    with right:
        altitude_data = flights["baro_altitude"].dropna()
        altitude_data = altitude_data[altitude_data.between(0, 15000)]
        if not altitude_data.empty:
            bins = pd.cut(altitude_data, bins=10)
            histogram = bins.value_counts().sort_index()
            histogram.index = [
                f"{interval.left:,.0f}–{interval.right:,.0f} m"
                for interval in histogram.index
            ]
            render_bar_chart(
                "Altitude distribution",
                "Aircraft with reported barometric altitude · 0–15,000 m",
                histogram,
                max_items=10,
                colors=["#8c75ed", "#927bed", "#9881ee", "#9e87ef", "#a48df0"] * 2,
            )
        else:
            st.markdown(
                '<div class="chart-card"><div class="chart-title">Altitude distribution</div>'
                '<div class="chart-empty">Altitude information is unavailable in this snapshot.</div></div>',
                unsafe_allow_html=True,
            )

    st.write("")
    status_data = pd.Series(
        {"Airborne": airborne, "On ground": grounded, "Unknown": unknown_status}
    )
    render_bar_chart(
        "Ground status distribution",
        "Reported status across aircraft with valid coordinates",
        status_data,
        max_items=3,
        colors=["#7657e8", "#38a88a", "#a4a1b5"],
    )

    st.caption("Live traffic charts describe the current OpenSky snapshot.")

    # --------------------------------------------------------
    # POSTGRESQL HISTORICAL INTELLIGENCE
    # --------------------------------------------------------
    st.divider()
    st.subheader("Historical intelligence")
    st.markdown(
        '<div class="section-note">Longitudinal analysis across the observations stored in your AeroPulse PostgreSQL database. These figures are historical, not current live traffic.</div>',
        unsafe_allow_html=True,
    )

    view = st.radio(
        "Historical analysis view",
        ["Traffic trends", "Flight performance", "Data quality", "Anomaly review"],
        horizontal=True,
        label_visibility="collapsed",
        key="historical_analytics_view",
    )
    refresh_col, info_col = st.columns([1, 5])
    with refresh_col:
        if st.button("↻ Refresh history", key="refresh_historical_analytics"):
            load_historical_traffic.clear()
            load_historical_performance.clear()
            load_historical_quality.clear()
            load_historical_anomalies.clear()
            st.rerun()
    with info_col:
        st.caption("Historical results are cached for 5 minutes to avoid repeatedly querying the database during dashboard refreshes.")

    try:
        if view == "Traffic trends":
            with st.spinner("Loading historical traffic analysis..."):
                historical = load_historical_traffic()
            overview = historical["overview"].iloc[0]
            h1, h2, h3, h4 = st.columns(4)
            h1.metric("Total observations", f"{int(overview['total_observations']):,}")
            h2.metric("Snapshots", f"{int(overview['total_snapshots']):,}")
            h3.metric("Unique aircraft seen", f"{int(overview['unique_aircraft']):,}")
            h4.metric("Countries recorded", f"{int(overview['countries']):,}")

            snapshots = historical["snapshots"]
            country_data = historical["countries"]
            trend_left, trend_right = st.columns(2, gap="large")
            with trend_left:
                st.markdown("**Aircraft activity across snapshots**")
                if not snapshots.empty:
                    chart = px.line(
                        snapshots,
                        x="observed_at",
                        y=["aircraft_count", "airborne_count", "ground_count"],
                        labels={
                            "observed_at": "Snapshot time",
                            "value": "Aircraft observations",
                            "variable": "Metric",
                        },
                        color_discrete_sequence=["#7657e8", "#9b86f5", "#e7a0b5"],
                    )
                    chart.update_layout(
                        template="plotly_white",
                        height=320,
                        margin=dict(l=12, r=12, t=18, b=12),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="#ffffff",
                        font=dict(family="DM Sans, sans-serif", color="#45445f", size=12),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                        hovermode="x unified",
                    )
                    chart.update_xaxes(showgrid=False, linecolor="#eceaf5", tickfont=dict(color="#85869d"))
                    chart.update_yaxes(showgrid=True, gridcolor="#f0eef8", zeroline=False, tickfont=dict(color="#85869d"))
                    chart.update_traces(line=dict(width=3), mode="lines+markers", marker=dict(size=5))
                    st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})
                else:
                    st.info("No historical snapshots are available yet.")
            with trend_right:
                st.markdown("**Top countries across history**")
                if not country_data.empty:
                    country_chart_data = country_data.sort_values("unique_aircraft", ascending=True)
                    country_chart = px.bar(
                        country_chart_data,
                        x="unique_aircraft",
                        y="origin_country",
                        orientation="h",
                        labels={
                            "unique_aircraft": "Unique aircraft",
                            "origin_country": "Country",
                        },
                        color_discrete_sequence=["#7657e8"],
                    )
                    country_chart.update_layout(
                        template="plotly_white",
                        height=320,
                        margin=dict(l=12, r=12, t=18, b=12),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="#ffffff",
                        font=dict(family="DM Sans, sans-serif", color="#45445f", size=12),
                        showlegend=False,
                    )
                    country_chart.update_xaxes(showgrid=True, gridcolor="#f0eef8", zeroline=False, tickfont=dict(color="#85869d"))
                    country_chart.update_yaxes(showgrid=False, tickfont=dict(color="#666580"), title=None)
                    country_chart.update_traces(marker_line_width=0, opacity=0.92, hovertemplate="%{y}: %{x:,} aircraft<extra></extra>")
                    st.plotly_chart(country_chart, width="stretch", config={"displayModeBar": False})
                else:
                    st.info("No country distribution is available yet.")

            quality_trends = historical["quality_trends"]
            if not quality_trends.empty:
                st.markdown("**Position-data quality by snapshot**")
                quality_chart = px.line(
                    quality_trends,
                    x="observed_at",
                    y=["missing_position_percentage", "stale_position_percentage"],
                    labels={
                        "observed_at": "Snapshot time",
                        "value": "Records (%)",
                        "variable": "Quality check",
                    },
                    color_discrete_sequence=["#7657e8", "#e7a0b5"],
                )
                quality_chart.update_layout(
                    template="plotly_white",
                    height=280,
                    margin=dict(l=12, r=12, t=18, b=12),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#ffffff",
                    font=dict(family="DM Sans, sans-serif", color="#45445f", size=12),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                    hovermode="x unified",
                )
                quality_chart.update_xaxes(showgrid=False, linecolor="#eceaf5", tickfont=dict(color="#85869d"))
                quality_chart.update_yaxes(showgrid=True, gridcolor="#f0eef8", zeroline=False, ticksuffix="%", rangemode="tozero", tickfont=dict(color="#85869d"))
                quality_chart.update_traces(line=dict(width=3), mode="lines+markers", marker=dict(size=5))
                st.plotly_chart(quality_chart, width="stretch", config={"displayModeBar": False})

            reliability = historical["reliability"].iloc[0]
            st.markdown("**Historical collection timing**")
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Measured intervals", f"{int(reliability['measured_intervals']):,}")
            r2.metric("Average interval", f"{reliability['average_interval_minutes']:.2f} min" if pd.notna(reliability['average_interval_minutes']) else "N/A")
            r3.metric("Within 14–16 min", f"{int(reliability['intervals_within_target']):,}")
            r4.metric("Over 20 min", f"{int(reliability['intervals_over_20_minutes']):,}")
            intervals = historical["intervals"]
            if not intervals.empty:
                with st.expander("View snapshot interval details"):
                    render_aeropulse_table(intervals.sort_values("observed_at", ascending=False), width="stretch", hide_index=True)

        elif view == "Flight performance":
            with st.spinner("Loading historical flight performance..."):
                performance = load_historical_performance()
            validated = performance["validated"].iloc[0]
            p1, p2, p3, p4 = st.columns(4)
            p1.metric("Validated airborne records", f"{int(validated['validated_velocity_records']):,}")
            p2.metric("Aircraft represented", f"{int(validated['validated_aircraft']):,}")
            p3.metric("Average airborne speed", f"{validated['average_airborne_velocity_ms']:.1f} m/s" if pd.notna(validated['average_airborne_velocity_ms']) else "N/A")
            p4.metric("Maximum airborne speed", f"{validated['maximum_airborne_velocity_ms']:.1f} m/s" if pd.notna(validated['maximum_airborne_velocity_ms']) else "N/A")

            behavior = performance["behavior"].iloc[0]
            vertical = performance["vertical"].iloc[0]
            b1, b2, b3 = st.columns(3)
            b1.metric("Airborne observations", f"{int(behavior['airborne_observations']):,}")
            b2.metric("Ground observations", f"{int(behavior['ground_observations']):,}")
            b3.metric("Ground-speed review flags", f"{int(behavior['ground_movement_review_records']):,}")
            v1, v2, v3 = st.columns(3)
            v1.metric("Climbing observations", f"{int(vertical['climbing_observations']):,}")
            v2.metric("Descending observations", f"{int(vertical['descending_observations']):,}")
            v3.metric("Level-flight observations", f"{int(vertical['level_flight_observations']):,}")

            rank_left, rank_right = st.columns(2, gap="large")
            with rank_left:
                st.markdown("**Top aircraft by validated speed**")
                render_aeropulse_table(performance["speed"], width="stretch", hide_index=True)
                st.markdown("**Top aircraft by altitude**")
                render_aeropulse_table(performance["altitude"], width="stretch", hide_index=True)
            with rank_right:
                st.markdown("**Top aircraft by climb rate**")
                render_aeropulse_table(performance["climb"], width="stretch", hide_index=True)
                st.markdown("**Airborne altitude summary**")
                render_aeropulse_table(
                    pd.DataFrame([{
                        "Altitude records": int(validated["airborne_altitude_records"]),
                        "Average altitude (m)": validated["average_airborne_altitude_m"],
                        "Maximum altitude (m)": validated["maximum_airborne_altitude_m"],
                        "Valid-position records": int(validated["airborne_records_with_valid_position"]),
                    }]),
                    width="stretch",
                    hide_index=True,
                )

        elif view == "Data quality":
            with st.spinner("Loading historical data-quality report..."):
                quality = load_historical_quality()
            report = quality["report"].iloc[0]
            total = int(report["total_observations"])
            fresh = int(report["fully_fresh_records"])
            freshness = (fresh / total * 100) if total else 0
            q1, q2, q3, q4 = st.columns(4)
            q1.metric("Total observations", f"{total:,}")
            q2.metric("Fully fresh records", f"{fresh:,}")
            q3.metric("Freshness rate", f"{freshness:.2f}%")
            q4.metric("Invalid coordinates", f"{int(report['invalid_coordinates']):,}")

            st.markdown("**Validation findings**")
            quality_rows = [
                ("Missing velocity", "missing_velocity"),
                ("Missing altitude", "missing_altitude"),
                ("Missing coordinates", "missing_coordinates"),
                ("Unknown ground status", "unknown_ground_status"),
                ("Negative velocity", "negative_velocity"),
                ("Velocity above 300 m/s", "velocity_above_300"),
                ("Velocity above 400 m/s", "velocity_above_400"),
                ("Ground-speed inconsistencies", "ground_speed_inconsistencies"),
                ("Missing position timestamps", "missing_position_timestamp"),
                ("Stale positions over 5 min", "stale_position_over_5min"),
                ("Stale positions over 15 min", "stale_position_over_15min"),
                ("Future position timestamps", "future_position_timestamp"),
                ("Missing contact timestamps", "missing_contact_timestamp"),
                ("Stale contact over 5 min", "stale_contact_over_5min"),
                ("Future contact timestamps", "future_contact_timestamp"),
                ("High-altitude review flags", "high_altitude_records"),
                ("Extreme vertical-rate flags", "extreme_vertical_rate_records"),
                ("Suspicious stationary aircraft", "suspicious_stationary_aircraft"),
                ("Stationary matching observations", "stationary_matching_observations"),
            ]
            quality_table = pd.DataFrame([
                {"Validation check": label, "Records": int(report[column])}
                for label, column in quality_rows
            ])
            render_aeropulse_table(quality_table, width="stretch", hide_index=True)

            timestamp_quality = quality["timestamps"].iloc[0]
            with st.expander("Timestamp quality details"):
                render_aeropulse_table(pd.DataFrame([timestamp_quality]), width="stretch", hide_index=True)
            quality_trends = quality["trends"]
            if not quality_trends.empty:
                st.markdown("**Data freshness trend across snapshots**")
                quality_chart = px.line(
                    quality_trends,
                    x="observed_at",
                    y=["missing_position_percentage", "stale_position_percentage"],
                    labels={
                        "observed_at": "Snapshot time",
                        "value": "Records (%)",
                        "variable": "Quality check",
                    },
                    color_discrete_sequence=["#7657e8", "#e7a0b5"],
                )
                quality_chart.update_layout(
                    template="plotly_white",
                    height=290,
                    margin=dict(l=12, r=12, t=18, b=12),
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#ffffff",
                    font=dict(family="DM Sans, sans-serif", color="#45445f", size=12),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
                    hovermode="x unified",
                )
                quality_chart.update_xaxes(showgrid=False, linecolor="#eceaf5", tickfont=dict(color="#85869d"))
                quality_chart.update_yaxes(showgrid=True, gridcolor="#f0eef8", zeroline=False, ticksuffix="%", rangemode="tozero", tickfont=dict(color="#85869d"))
                quality_chart.update_traces(line=dict(width=3), mode="lines+markers", marker=dict(size=5))
                st.plotly_chart(quality_chart, width="stretch", config={"displayModeBar": False})
            st.caption("Validation categories can overlap. Thresholds are investigation rules, not certified aviation limits; fully fresh is based on the project's defined timestamp, position and velocity checks.")

        else:  # Anomaly review
            with st.spinner("Loading anomaly investigation results..."):
                anomalies = load_historical_anomalies()
            anomaly_summary = anomalies["summary"].iloc[0]
            x1, x2, x3, x4 = st.columns(4)
            x1.metric("High-altitude flags", f"{int(anomaly_summary['high_altitude_records']):,}")
            x2.metric("Extreme climb flags", f"{int(anomaly_summary['extreme_climb_records']):,}")
            x3.metric("Extreme descent flags", f"{int(anomaly_summary['extreme_descent_records']):,}")
            x4.metric("Total flagged records", f"{int(anomaly_summary['total_flagged_records']):,}")
            st.caption("Flag categories may overlap. These records are candidates for manual review, not confirmed errors.")

            anomaly_left, anomaly_right = st.columns(2, gap="large")
            with anomaly_left:
                st.markdown("**Suspicious velocity records**")
                render_aeropulse_table(anomalies["velocity"], width="stretch", hide_index=True)
                st.markdown("**High-altitude records**")
                render_aeropulse_table(anomalies["altitude"], width="stretch", hide_index=True)
                st.markdown("**Repeated high-altitude aircraft**")
                render_aeropulse_table(anomalies["repeated_altitude"], width="stretch", hide_index=True)
            with anomaly_right:
                st.markdown("**Suspicious stationary aircraft**")
                render_aeropulse_table(anomalies["stationary"], width="stretch", hide_index=True)
                st.markdown("**Stale position records**")
                render_aeropulse_table(anomalies["stale_positions"], width="stretch", hide_index=True)

    except Exception as error:
        st.error(f"Could not load historical analytics: {error}")
        st.caption("Check that PostgreSQL is running, analytics.py is in the project folder, and the database connection settings are valid.")

    st.caption("Collection monitoring below reports the separate historical collection process.")

    # --------------------------------------------------------
    # HISTORICAL COLLECTION MONITORING
    # --------------------------------------------------------
    st.divider()
    st.subheader("Collection monitoring")
    st.markdown(
    '<div class="section-note">Health and performance of the 15-minute historical data collector, tracked through the Neon database.</div>',
    unsafe_allow_html=True,
)
    try:
        monitoring_summary = get_collection_monitoring_summary().iloc[0]
        collection_history = get_collection_run_history()

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Successful cycles", f"{int(monitoring_summary['successful_cycles']):,}")
        m2.metric("Failed cycles", f"{int(monitoring_summary['failed_cycles']):,}")
        m3.metric("Records collected", f"{int(monitoring_summary['total_records_saved']):,}")

        average_duration = monitoring_summary["average_duration_seconds"]
        m4.metric(
            "Avg. collection time",
            f"{average_duration:.2f} sec" if pd.notna(average_duration) else "N/A",
        )

        last_success = monitoring_summary["last_successful_collection"]
        minutes_since_success = monitoring_summary["minutes_since_last_success"]
        if pd.notna(last_success):
            last_success_text = last_success.strftime("%d %b %Y · %H:%M:%S")
            age_text = (
                f"{minutes_since_success:.1f} minutes ago"
                if pd.notna(minutes_since_success)
                else "Age unavailable"
            )
            st.caption(f"Last successful collection: {last_success_text} · {age_text}")
        else:
            st.warning("No successful collection has been recorded yet.")

        if not collection_history.empty:
            st.write("")
            history_col, table_col = st.columns([1.15, 1], gap="large")
            with history_col:
                successful_history = collection_history[
                    collection_history["status"] == "Success"
                ].dropna(subset=["records_saved"])
                if not successful_history.empty:
                    chart_data = (
                        successful_history
                        .sort_values("collected_at")
                        .set_index("collected_at")[["records_saved"]]
                    )
                    st.markdown("**Records saved per collection**")
                    collection_chart = px.line(
                        successful_history.sort_values("collected_at"),
                        x="collected_at",
                        y="records_saved",
                        labels={
                            "collected_at": "Collection time",
                            "records_saved": "Records saved",
                        },
                        color_discrete_sequence=["#7657e8"],
                        markers=True,
                    )
                    collection_chart.update_layout(
                        template="plotly_white",
                        height=300,
                        margin=dict(l=12, r=12, t=18, b=12),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="#ffffff",
                        font=dict(family="DM Sans, sans-serif", color="#45445f", size=12),
                        showlegend=False,
                        hovermode="x unified",
                    )
                    collection_chart.update_xaxes(
                        showgrid=False,
                        linecolor="#eceaf5",
                        tickfont=dict(color="#85869d"),
                    )
                    collection_chart.update_yaxes(
                        showgrid=True,
                        gridcolor="#f0eef8",
                        zeroline=False,
                        tickfont=dict(color="#85869d"),
                    )
                    collection_chart.update_traces(
                        line=dict(color="#7657e8", width=3),
                        marker=dict(color="#7657e8", size=7),
                        hovertemplate="%{x|%d %b %H:%M}<br>%{y:,} records<extra></extra>",
                    )
                    st.plotly_chart(
                        collection_chart,
                        width="stretch",
                        config={"displayModeBar": False},
                    )
                else:
                    st.info("No successful collection data is available to chart.")

            with table_col:
                st.markdown("**Recent collection runs**")
                display_history = collection_history.sort_values(
                    "collected_at", ascending=False
                ).head(10).copy()
                display_history["collected_at"] = display_history[
                    "collected_at"
                ].dt.strftime("%d %b %H:%M:%S")
                display_history["duration_seconds"] = display_history[
                    "duration_seconds"
                ].map(lambda value: f"{value:.2f} sec" if pd.notna(value) else "N/A")
                display_history = display_history.rename(
                    columns={
                        "collected_at": "Collected at",
                        "status": "Status",
                        "records_saved": "Records saved",
                        "duration_seconds": "Duration",
                    }
                )
                render_aeropulse_table(
                    display_history,
                    width="stretch",
                    hide_index=True,
                )
        else:
            st.info("No collection runs found in Neon yet. Run the collector to begin recording history.")

    except Exception as error:
        st.error(f"Could not load collection monitoring data: {error}")

# ============================================================
# AIRCRAFT INTELLIGENCE PAGE
# ============================================================

elif page == "Aircraft":
    st.subheader("Aircraft intelligence")
    st.markdown(
        '<div class="section-note">Search the aircraft records returned in the current global snapshot.</div>',
        unsafe_allow_html=True,
    )

    search_col, status_col = st.columns([2, 1])
    with search_col:
        search_query = st.text_input(
            "Search aircraft",
            placeholder="Callsign, ICAO24, or country...",
            key="aeropulse_aircraft_search",
        )
    with status_col:
        status_filter = st.selectbox(
            "Ground status",
            ["All statuses", "Airborne", "On Ground", "Unknown"],
        )

    table_columns = [
        "icao24",
        "callsign",
        "origin_country",
        "latitude",
        "longitude",
        "baro_altitude",
        "velocity",
        "true_track",
        "on_ground",
    ]
    table = flights.loc[:, table_columns].copy()
    table["status"] = table["on_ground"].map(aircraft_status)
    table = table.drop(columns=["on_ground"])

    if search_query.strip():
        query = search_query.strip().casefold()
        search_fields = table[["icao24", "callsign", "origin_country"]].fillna("").astype(str)
        mask = search_fields.apply(
            lambda col: col.str.casefold().str.contains(query, regex=False, na=False)
        ).any(axis=1)
        table = table.loc[mask].copy()

    if status_filter != "All statuses":
        table = table.loc[table["status"] == status_filter].copy()

    st.caption(f"{len(table):,} matching aircraft")
    st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        height=520,
        column_config={
            "icao24": st.column_config.TextColumn("ICAO24"),
            "callsign": st.column_config.TextColumn("Callsign"),
            "origin_country": st.column_config.TextColumn("Origin country"),
            "latitude": st.column_config.NumberColumn("Latitude", format="%.4f"),
            "longitude": st.column_config.NumberColumn("Longitude", format="%.4f"),
            "baro_altitude": st.column_config.NumberColumn("Altitude (m)", format="%.0f"),
            "velocity": st.column_config.NumberColumn("Speed (m/s)", format="%.1f"),
            "true_track": st.column_config.NumberColumn("Heading (°)", format="%.0f"),
            "status": st.column_config.TextColumn("Status"),
        },
    )

    csv_data = table.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download filtered aircraft CSV",
        data=csv_data,
        file_name="aeropulse_aircraft_filtered.csv",
        mime="text/csv",
        width="stretch",
    )

# ============================================================
# DATA SOURCE FOOTER
# ============================================================

st.divider()
footer_left, footer_right = st.columns([2, 1])
with footer_left:
    st.markdown("**AeroPulse**  ·  Global Aviation Intelligence")
    st.caption("Source: OpenSky Network · ADS-B state-vector observations · `/api/states/all`")
    st.caption("Coverage, availability, and position accuracy may vary. These observations are not a complete scheduled-flight dataset.")
with footer_right:
    st.caption(f"API snapshot: {snapshot_text}")
    st.caption(f"Last fetched: {fetch_text}")
    st.caption("Version 0.7.1")
