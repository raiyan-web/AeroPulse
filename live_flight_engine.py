
import os
import requests
import pandas as pd
from datetime import datetime


class LiveFlightEngine:

    BASE_URL = "https://api.adsb.lol/v2"

    def __init__(self, latitude=13.0827, longitude=80.2707, radius=100):
        self.latitude = latitude
        self.longitude = longitude
        self.radius = radius
        self.flights = pd.DataFrame()

    def fetch_flights(self):

        url = (
            f"{self.BASE_URL}/point/"
            f"{self.latitude}/{self.longitude}/{self.radius}"
        )

        print("\nConnecting to live aviation API...")

        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()

            data = response.json()
            aircraft = data.get("ac", [])

            self.flights = pd.DataFrame(aircraft)

            print(f"Aircraft received: {len(self.flights)}")

        except requests.exceptions.RequestException as error:
            print("API connection error:", error)

        except ValueError as error:
            print("Invalid API response:", error)

    def process_data(self):

        if self.flights.empty:
            print("No aircraft data to process.")
            return

        columns = {
            "flight": "callsign",
            "hex": "icao24",
            "r": "registration",
            "t": "aircraft_type",
            "lat": "latitude",
            "lon": "longitude",
            "alt_baro": "altitude_ft",
            "gs": "ground_speed_knots",
            "track": "heading"
        }

        self.flights.rename(columns=columns, inplace=True)

        required = [
            "icao24",
            "callsign",
            "registration",
            "aircraft_type",
            "latitude",
            "longitude",
            "altitude_ft",
            "ground_speed_knots",
            "heading"
        ]

        for column in required:
            if column not in self.flights.columns:
                self.flights[column] = None

        self.flights = self.flights[required].copy()

        self.flights["callsign"] = (
            self.flights["callsign"].fillna("").str.strip()
        )

        print("Flight data processed successfully.")

    def display_flights(self):

        if self.flights.empty:
            print("No aircraft available.")
            return

        print("\n========== LIVE FLIGHT DATA ==========")

        print(self.flights.to_string(index=False))

        print("\nTotal aircraft:", len(self.flights))

    def save_data(self):

        if self.flights.empty:
            print("No data available to save.")
            return

        os.makedirs("data", exist_ok=True)

        self.flights["fetched_at"] = datetime.now().isoformat()

        self.flights.to_csv(
            "data/live_flights.csv",
            index=False
        )

        print("\nData saved successfully!")

    def run(self):

        print("\nStarting AeroPulse Live Engine...")

        self.fetch_flights()
        self.process_data()
        self.display_flights()
        self.save_data()

        print("\nAeroPulse session completed!")


if __name__ == "__main__":
    engine = LiveFlightEngine()
    engine.run()
