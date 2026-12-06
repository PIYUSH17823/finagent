import asyncio
import logging

from app.core.database import SessionLocal
from app.services import reminder_service

logger = logging.getLogger("finagent.scheduler")


async def reminder_loop(stop_event: asyncio.Event, interval_seconds: int = 60) -> None:
    """Periodically check whether the daily expense logging reminder is due."""
    while not stop_event.is_set():
        try:
            with SessionLocal() as db:
                if reminder_service.run_scheduler_tick(db):
                    logger.info("Scheduled daily expense reminder triggered.")
        except Exception as exc:
            logger.warning("Reminder scheduler tick failed: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval_seconds)
        except asyncio.TimeoutError:
            continue
