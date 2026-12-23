
import time
import logging

from collector import collect_snapshot


# Collection interval: 15 minutes
INTERVAL_SECONDS = 15 * 60


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler("collector.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)


def run_scheduler():

    logging.info("AeroPulse historical collector started.")
    logging.info("Collection interval: 15 minutes.")

    while True:

        started = time.monotonic()
        count = None
        success = False

        try:
            count = collect_snapshot()
            success = True

        except Exception:
            logging.exception("Collection failed.")

        elapsed = time.monotonic() - started

        if success:
            logging.info(
                "Collection completed. Saved observations: %s | Duration: %.2f seconds",
                count,
                elapsed
            )
        else:
            logging.info(
                "Collection attempt duration: %.2f seconds",
                elapsed
            )

        wait_time = max(0, INTERVAL_SECONDS - elapsed)

        logging.info(
            "Next collection in approximately %d seconds.",
            wait_time
        )

        try:
            time.sleep(wait_time)

        except KeyboardInterrupt:
            break

    logging.info("AeroPulse collector stopped safely.")


if __name__ == "__main__":

    try:
        run_scheduler()

    except KeyboardInterrupt:
        logging.info("AeroPulse collector interrupted.")
