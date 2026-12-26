"""Asynchronous AI ball-by-ball commentary service with batching, retry/backoff, and observability."""

import asyncio
import json
import logging
import re
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.ai.provider import AIProviderError, get_ai_provider
from app.core.config import settings
from app.models.ball import Ball
from app.websocket.pubsub import event_pubsub

logger = logging.getLogger(__name__)

COMMENTARY_SYSTEM_PROMPT = (
    "You are an energetic cricket commentator writing ONE crisp sentence per delivery. "
    "Use ONLY the exact facts provided for each ball (batter, bowler, runs_batter, runs_extras, "
    "extra_type, is_wicket, wicket_type, over, ball_in_over). "
    "Never invent player stats, historical records, or match situations. "
    "Return ONLY a JSON array of objects: [{\"seq\": <int>, \"commentary\": \"<string>\"}]. "
    "Never mix facts from one ball into another."
)


def _format_mock_commentary(ball: Ball) -> str:
    """Fact-strict deterministic commentary used in mock/offline dev mode."""
    if ball.is_wicket:
        how = ball.wicket_type or "out"
        return f"WICKET! {ball.bowler} dismisses {ball.batter} ({how}) on ball {ball.over}.{ball.ball_in_over}."
    if ball.extra_type == "wide":
        return f"WIDE! {ball.bowler} drifts one down the leg side — {ball.total_runs} extra run to the total."
    if ball.extra_type == "noball":
        extra_note = f" and {ball.runs_batter} off the bat" if ball.runs_batter else ""
        return f"NO BALL! {ball.bowler} oversteps{extra_note} — {ball.total_runs} run(s) added."
    if ball.runs_batter == 6:
        return f"SIX! {ball.batter} launches {ball.bowler} high over the rope for a maximum!"
    if ball.runs_batter == 4:
        return f"FOUR! {ball.batter} finds the gap against {ball.bowler} and races to the boundary."
    if ball.runs_batter == 0:
        return f"DOT BALL. Tight delivery from {ball.bowler} keeps {ball.batter} quiet."
    if ball.runs_batter == 1:
        return f"Single taken — {ball.batter} works {ball.bowler} away to rotate the strike."
    if ball.runs_batter == 2:
        return f"TWO runs! {ball.batter} places {ball.bowler} into space and runs well."
    return f"{ball.runs_batter} runs! {ball.batter} picks up brisk runs off {ball.bowler}."


class CommentaryService:
    """
    Non-blocking background commentary queue.
    Balls are ALWAYS stored and broadcast before commentary runs.
    """

    def __init__(self) -> None:
        self._queue: asyncio.Queue[tuple[str, int]] = asyncio.Queue()
        self._task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()
        self.processed_count: int = 0
        self.failed_count: int = 0
        self.last_error: Optional[str] = None
        self._backoff_seconds: float = 0.0

    def status(self) -> Dict:
        return {
            "running": self._task is not None and not self._task.done(),
            "queue_size": self._queue.qsize(),
            "processed_count": self.processed_count,
            "failed_count": self.failed_count,
            "last_error": self.last_error,
            "provider": settings.AI_PROVIDER,
        }

    def enqueue(self, match_id: str, seq: int) -> None:
        """Fire-and-forget enqueue — never awaits external AI or blocks simulator."""
        try:
            self._queue.put_nowait((match_id, seq))
        except Exception:
            pass

    def start(self, session_factory: async_sessionmaker) -> None:
        if self._task is not None and not self._task.done():
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(
            self._worker_loop(session_factory),
            name="ai-commentary-worker",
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

    async def _worker_loop(self, session_factory: async_sessionmaker) -> None:
        batch_size = max(1, settings.AI_COMMENTARY_BATCH_SIZE)
        flush_seconds = max(0.2, settings.AI_COMMENTARY_FLUSH_SECONDS)

        while not self._stop_event.is_set():
            if self._backoff_seconds > 0:
                await asyncio.sleep(self._backoff_seconds)
                self._backoff_seconds = 0.0

            batch_keys: List[tuple[str, int]] = []
            try:
                first = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                batch_keys.append(first)
            except asyncio.TimeoutError:
                # Also pick up any pending balls from DB (e.g., after restart or standalone worker mode)
                await self._process_pending_db_balls(session_factory, limit=batch_size)
                continue

            deadline = asyncio.get_running_loop().time() + flush_seconds
            while len(batch_keys) < batch_size:
                remaining = deadline - asyncio.get_running_loop().time()
                if remaining <= 0:
                    break
                try:
                    item = await asyncio.wait_for(self._queue.get(), timeout=remaining)
                    if item not in batch_keys:
                        batch_keys.append(item)
                except asyncio.TimeoutError:
                    break

            try:
                await self._process_batch(session_factory, batch_keys)
            except Exception as exc:
                self.failed_count += len(batch_keys)
                self.last_error = str(exc)
                logger.warning("Commentary batch failed (ball feed unaffected): %s", exc)

    async def _process_pending_db_balls(self, session_factory: async_sessionmaker, limit: int = 4) -> None:
        async with session_factory() as db:
            # Prioritize newest pending balls so live viewers get commentary immediately
            result = await db.execute(
                select(Ball.match_id, Ball.seq)
                .where(Ball.commentary_status == "pending")
                .order_by(Ball.seq.desc())
                .limit(limit)
            )
            keys = [(row[0], row[1]) for row in result.all()]
        if keys:
            keys.sort(key=lambda x: x[1])
            await self._process_batch(session_factory, keys)

    async def _process_batch(
        self,
        session_factory: async_sessionmaker,
        batch_keys: List[tuple[str, int]],
    ) -> None:
        async with session_factory() as db:
            balls: List[Ball] = []
            for match_id, seq in batch_keys:
                q = await db.execute(
                    select(Ball).where(Ball.match_id == match_id, Ball.seq == seq)
                )
                ball = q.scalar_one_or_none()
                if ball is not None and ball.commentary_status != "done":
                    balls.append(ball)

            if not balls:
                return

            provider = get_ai_provider()
            commentary_map: Dict[int, str] = {}

            if provider.name == "mock":
                for b in balls:
                    commentary_map[b.seq] = _format_mock_commentary(b)
            else:
                try:
                    commentary_map = await self._call_ai_batch(provider, balls)
                except AIProviderError as exc:
                    self.last_error = str(exc)
                    # On 429 or outage: keep status='pending' so jobs are preserved & retry with backoff.
                    if exc.status_code == 429:
                        self._backoff_seconds = 10.0
                    else:
                        self._backoff_seconds = 5.0
                    self.failed_count += len(balls)
                    logger.warning(
                        "AI commentary unavailable (%s); leaving %d ball(s) pending.",
                        exc,
                        len(balls),
                    )
                    return

            updated_events = []
            for b in balls:
                line = commentary_map.get(b.seq)
                if not line:
                    # Do not pretend AI succeeded if a ball was omitted from response
                    b.commentary_status = "pending"
                    continue
                b.ai_commentary = line.strip()
                b.commentary_status = "done"
                self.processed_count += 1
                self.last_error = None
                updated_events.append(
                    (
                        b.match_id,
                        {
                            "type": "commentary",
                            "seq": b.seq,
                            "ai_commentary": b.ai_commentary,
                            "commentary_status": "done",
                        },
                    )
                )

            await db.commit()

        # Notify connected clients AFTER DB update commits
        for match_id, event in updated_events:
            await event_pubsub.publish(match_id, event)

    async def _call_ai_batch(self, provider, balls: List[Ball]) -> Dict[int, str]:
        facts = [
            {
                "seq": b.seq,
                "over": b.over,
                "ball_in_over": b.ball_in_over,
                "batter": b.batter,
                "bowler": b.bowler,
                "runs_batter": b.runs_batter,
                "runs_extras": b.runs_extras,
                "total_runs": b.total_runs,
                "extra_type": b.extra_type,
                "is_legal": b.is_legal,
                "is_wicket": b.is_wicket,
                "wicket_type": b.wicket_type,
            }
            for b in balls
        ]
        prompt = (
            "Write one short, vivid commentary sentence per ball below. "
            "Use ONLY the fields in each object. Return JSON array only.\n"
            + json.dumps(facts, indent=2)
        )
        raw = await provider.generate(
            prompt=prompt,
            system_prompt=COMMENTARY_SYSTEM_PROMPT,
            max_tokens=max(512, len(balls) * 256),
            temperature=0.35,
        )
        match = re.search(r"\[.*\]", raw, re.DOTALL)
        if not match:
            raise AIProviderError("AI commentary response did not contain a JSON array.")
        try:
            items = json.loads(match.group(0))
            result: Dict[int, str] = {}
            for item in items:
                if isinstance(item, dict) and "seq" in item and "commentary" in item:
                    result[int(item["seq"])] = str(item["commentary"]).strip()
            return result
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            raise AIProviderError(f"Malformed AI commentary JSON payload: {exc}")


commentary_service = CommentaryService()
