"""Program that sends reminders: python -m app.reminders.worker

With --once it sends what is due and stops, for hosts that start it on a schedule.
Otherwise it checks every minute. It runs next to the API as its own process.
Spring equivalent: a @Scheduled method, but in a separate application, so slow emails
never slow down the API.
"""

import argparse
import logging
import signal
import time
from collections.abc import Sequence

from app.reminders.service import send_due_reminders

SECONDS_BETWEEN_ROUNDS = 60

logger = logging.getLogger(__name__)


def main(args: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Sends reminder emails.")
    parser.add_argument("--once", action="store_true", help="send what is due and stop")
    options = parser.parse_args(args)  # None means the real command line

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    if options.once:
        run_once()
    else:
        run_forever()


def run_once() -> None:
    failed = send_due_reminders()
    if failed:
        raise SystemExit(f"{failed} reminder(s) failed")
    logger.info("Done")


def run_forever() -> None:
    # Docker stops a program with SIGTERM. Treat it like Ctrl+C.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    logger.info("Reminder worker started")
    try:
        while True:
            try:
                send_due_reminders()
            except Exception:
                # For example, the database is restarting. Try again next round.
                logger.exception("This round failed")
            time.sleep(SECONDS_BETWEEN_ROUNDS)
    except KeyboardInterrupt:
        logger.info("Reminder worker stopped")


if __name__ == "__main__":
    main()
