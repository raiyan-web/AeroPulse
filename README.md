# AeroPulse

**An Aviation Intelligence & Analytics Platform**

AeroPulse is a Python-based aviation analytics platform that combines live aircraft tracking, historical flight data collection, interactive visualizations, and data quality monitoring in one dashboard.

## Features

- **Live Flight Radar:** Track aircraft using live data from the OpenSky Network API.
- **Aviation Analytics:** Explore aircraft traffic and flight performance.
- **Historical Data Collection:** Store aircraft observations in PostgreSQL.
- **Data Quality Monitoring:** Identify missing or unusual data values.
- **Anomaly Review:** Review heuristic indicators for unusual flight observations.
- **Collection Monitoring:** Monitor historical data collection activity.
- **Interactive Dashboard:** Explore aviation data through a Streamlit interface.

## Technology Stack

- Python
- Streamlit
- PostgreSQL
- Pandas and NumPy
- Plotly
- Folium
- OpenSky Network API
- Psycopg

## Project Structure

```text
AeroPulse/
├── analytics.py
├── collector.py
├── dashboard.py
├── database.py
├── live_flight_engine.py
├── main.py
├── monitoring.py
├── scheduler.py
├── requirements.txt
└── .gitignore
```

## Installation

Clone the repository:

```bash
git clone https://github.com/raiyan-web/AeroPulse.git
cd AeroPulse
```

Create and activate a virtual environment:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

## Database Configuration

Create a `.env` file in the project root:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
```

Configure PostgreSQL and create the required `aircraft_observations` table before running database-dependent features.

Never upload your actual `.env` file or database credentials to GitHub.

## Running AeroPulse

Start the dashboard:

```bash
python -m streamlit run dashboard.py
```

Run one historical data collection:

```bash
python collector.py
```

Start the scheduled collector:

```bash
python scheduler.py
```

Run the live flight engine:

```bash
python main.py
```

## Data Source

Aircraft tracking data is obtained from the [OpenSky Network API](https://openskynetwork.github.io/opensky-api/).

## Disclaimer

AeroPulse is an educational and analytical project. Its anomaly indicators are heuristic investigation aids, not certified aviation safety limits or operational flight instructions. It is not intended for safety-critical decisions or real-world flight operations.

## Author

**AeroPulse Developer**

GitHub: [raiyan-web](https://github.com/raiyan-web)

---

*Actively under development.*
