
from live_flight_engine import LiveFlightEngine


def main():

    print("=" * 50)
    print("       AEROPULSE LIVE FLIGHT INTELLIGENCE")
    print("=" * 50)

    engine = LiveFlightEngine(
        latitude=13.0827,
        longitude=80.2707,
        radius=100
    )

    engine.run()

    print("\nAeroPulse live tracking session completed.")


if __name__ == "__main__":
    main()
