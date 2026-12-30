"""Run independently with python -m backend.outbox."""
import logging
import os
import time
from datetime import timedelta
from uuid import UUID

import httpx
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from backend.database import SessionLocal
from backend.models.payment import BookingOutbox

logger = logging.getLogger(__name__)


def configuration():
    base = os.getenv("RELAY_API_URL", "http://127.0.0.1:8001").rstrip("/")
    try:
        endpoint = str(UUID(os.getenv("RELAY_ENDPOINT_ID", "")))
    except ValueError:
        raise SystemExit("Set RELAY_ENDPOINT_ID to a registered Relay endpoint UUID") from None
    return base, endpoint


def publish_one(client, endpoint, sessions=SessionLocal):
    # Lock only one outbox row. A crash before commit retries the same UUID.
    with sessions.begin() as db:
        row = db.scalar(select(BookingOutbox).where(
            BookingOutbox.next_attempt_at <= func.now()
        ).order_by(BookingOutbox.next_attempt_at, BookingOutbox.id)
          .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False

        row.attempts += 1
        event_id = str(row.id)
        try:
            response = client.post("/api/v1/events", json={
                "id": event_id, "event_type": "booking.confirmed",
                "payload": row.payload, "endpoint_ids": [endpoint],
            })
            response.raise_for_status()
            result = response.json()
            if not isinstance(result, dict) or result.get("id") != event_id:
                raise ValueError("Unexpected Relay acknowledgement")
        except (httpx.HTTPError, ValueError) as exc:
            delay = 2 ** min(row.attempts, 8)
            row.next_attempt_at = func.clock_timestamp() + timedelta(seconds=delay)
            reason = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
            logger.warning("Relay event %s failed (%s), retry in %ss", event_id, reason, delay)
        else:
            row.published_at = func.clock_timestamp()
            row.next_attempt_at = None
        return True


def main():
    base, endpoint = configuration()
    with httpx.Client(base_url=base, timeout=5, trust_env=False) as client:
        while True:
            try:
                if not publish_one(client, endpoint):
                    time.sleep(1)
            except SQLAlchemyError:
                logger.error("Outbox database unavailable or migration missing")
                time.sleep(5)


if __name__ == "__main__":
    main()
