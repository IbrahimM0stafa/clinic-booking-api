"""Program that sends reminders: python -m app.reminders.worker

It runs next to the API as its own process. Spring equivalent: a @Scheduled method,
but in a separate application, so slow emails never slow down the API.
"""

import logging
import signal
import time

from app.reminders.service import send_due_reminders

SECONDS_BETWEEN_ROUNDS = 60

logger = logging.getLogger(__name__)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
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
