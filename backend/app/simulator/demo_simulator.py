"""Always-live demo match simulator with PostgreSQL advisory lock for single-leader safety."""

import asyncio
import logging
import time
from typing import Dict, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import settings
from app.services.ball_service import ensure_demo_match, record_next_simulated_ball

logger = logging.getLogger(__name__)

# Stable 64-bit integer key for pg_try_advisory_lock on the demo simulator
DEMO_ADVISORY_LOCK_ID = 74208192045


class DemoSimulator:
    """Continuously drives the 'demo' match every SIMULATOR_INTERVAL_SECONDS (2.5s)."""

    def __init__(self) -> None:
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self.running: bool = False
        self.has_lock: bool = False
        self.balls_generated: int = 0
        self.last_ball_at: Optional[float] = None
        self.last_error: Optional[str] = None
        self.started_at: Optional[float] = None

    def status(self) -> Dict:
        return {
            "enabled": settings.DEMO_SIMULATOR_ENABLED,
            "running": self.running,
            "has_leader_lock": self.has_lock,
            "match_id": settings.DEMO_MATCH_ID,
            "interval_seconds": settings.SIMULATOR_INTERVAL_SECONDS,
            "balls_generated": self.balls_generated,
            "last_ball_at": self.last_ball_at,
            "last_error": self.last_error,
        }

    def start(self, session_factory: async_sessionmaker) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._run_loop(session_factory),
            name="demo-match-simulator",
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self.running = False
        self.has_lock = False

    async def _run_loop(self, session_factory: async_sessionmaker) -> None:
        self.started_at = time.time()
        lock_conn = None

        try:
            # Ensure demo match row exists immediately on startup
            async with session_factory() as db:
                match = await ensure_demo_match(db)
                is_fresh = match.next_seq == 1

            # Prevent duplicate simulators across multiple backend instances on PostgreSQL
            if settings.is_postgres:
                from app.database.session import engine

                lock_conn = await engine.connect()
                res = await lock_conn.execute(
                    text("SELECT pg_try_advisory_lock(:lock_id)"),
                    {"lock_id": DEMO_ADVISORY_LOCK_ID},
                )
                acquired = bool(res.scalar_one())
                if not acquired:
                    logger.info("Another backend instance holds the demo simulator advisory lock; standing by.")
                    await lock_conn.close()
                    lock_conn = None
                    return
                self.has_lock = True
            else:
                self.has_lock = True

            self.running = True
            interval = min(max(settings.SIMULATOR_INTERVAL_SECONDS, 0.2), 2.9)

            # Give fans a short initial prediction window before over 1 begins
            if is_fresh and settings.INITIAL_PREDICTION_WINDOW_SECONDS > 0:
                logger.info(
                    "Initial prediction window open for %.1fs before over 1 starts...",
                    settings.INITIAL_PREDICTION_WINDOW_SECONDS,
                )
                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=settings.INITIAL_PREDICTION_WINDOW_SECONDS,
                    )
                    return
                except asyncio.TimeoutError:
                    pass

            logger.info("Demo match simulator started (interval=%.2fs)", interval)
            while not self._stop_event.is_set():
                tick_start = time.monotonic()
                try:
                    async with session_factory() as db:
                        await record_next_simulated_ball(db, settings.DEMO_MATCH_ID)
                    self.balls_generated += 1
                    self.last_ball_at = time.time()
                    self.last_error = None
                except Exception as exc:
                    self.last_error = str(exc)
                    logger.exception("Simulator tick error: %s", exc)

                elapsed = time.monotonic() - tick_start
                sleep_for = max(0.05, interval - elapsed)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=sleep_for)
                    break
                except asyncio.TimeoutError:
                    continue

        except asyncio.CancelledError:
            pass
        finally:
            self.running = False
            if lock_conn is not None:
                try:
                    await lock_conn.execute(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": DEMO_ADVISORY_LOCK_ID},
                    )
                    await lock_conn.close()
                except Exception:
                    pass
                self.has_lock = False


demo_simulator = DemoSimulator()
