"""WebSocket hub with race-safe subscribe -> buffer -> replay -> drain -> live + gap recovery."""

import asyncio
import logging
from typing import Any, Dict, List

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models.ball import Ball
from app.services.scoring_service import ball_to_ws_payload
from app.websocket.pubsub import event_pubsub

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Tracks active connections and handles gap-free reconnection replay."""

    def __init__(self) -> None:
        self._connections: Dict[str, int] = {}

    def total_connections(self, match_id: str | None = None) -> int:
        if match_id is not None:
            return self._connections.get(match_id, 0)
        return sum(self._connections.values())

    async def handle_client(
        self,
        websocket: WebSocket,
        match_id: str,
        since: int,
        session_factory: async_sessionmaker,
    ) -> None:
        """
        Race-safe replay algorithm:
        1. Subscribe to the live event channel FIRST (and await Redis SUBSCRIBE confirmation).
        2. Live events arriving during DB read buffer in `queue`.
        3. Query DB for all persisted balls with seq > since in ascending order.
        4. Send every missed ball in ascending seq order, tracking `last_sent_seq`.
        5. Drain buffered events, dropping duplicates (seq <= last_sent_seq) and backfilling any
           unexpected gaps (seq > last_sent_seq + 1) from DB before emitting seq.
        6. Stream all subsequent live events continuously with the same gap/dup guard.
        """
        await websocket.accept()
        self._connections[match_id] = self._connections.get(match_id, 0) + 1

        # Step 1: Subscribe FIRST before querying DB so zero live events slip into the gap.
        queue = await event_pubsub.subscribe(match_id)
        last_sent_seq = max(0, since)

        receive_task: asyncio.Task | None = None
        try:
            # Step 2 & 3: Fetch stored missed balls in ascending seq order.
            async with session_factory() as db:
                result = await db.execute(
                    select(Ball)
                    .where(Ball.match_id == match_id, Ball.seq > last_sent_seq)
                    .order_by(Ball.seq.asc())
                )
                missed_balls: List[Ball] = list(result.scalars().all())

            # Step 4: Send replayed balls in strict ascending order.
            for ball in missed_balls:
                await websocket.send_json(ball_to_ws_payload(ball))
                last_sent_seq = ball.seq

            # Step 5: Drain buffered events that arrived while DB replay ran.
            while not queue.empty():
                event = queue.get_nowait()
                last_sent_seq = await self._send_if_new(
                    websocket, match_id, event, last_sent_seq, session_factory
                )

            receive_task = asyncio.create_task(self._drain_client_messages(websocket))

            # Step 6: Forward live events until disconnect.
            while True:
                queue_task = asyncio.create_task(queue.get())
                done, _ = await asyncio.wait(
                    {queue_task, receive_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if receive_task in done:
                    queue_task.cancel()
                    break
                event = queue_task.result()
                last_sent_seq = await self._send_if_new(
                    websocket, match_id, event, last_sent_seq, session_factory
                )

        except WebSocketDisconnect:
            pass
        except Exception as exc:
            logger.debug("WebSocket client error on match=%s: %s", match_id, exc)
        finally:
            if receive_task is not None and not receive_task.done():
                receive_task.cancel()
            await event_pubsub.unsubscribe(match_id, queue)
            current = self._connections.get(match_id, 1) - 1
            if current <= 0:
                self._connections.pop(match_id, None)
            else:
                self._connections[match_id] = current

    @staticmethod
    async def _send_if_new(
        websocket: WebSocket,
        match_id: str,
        event: Dict[str, Any],
        last_sent_seq: int,
        session_factory: async_sessionmaker,
    ) -> int:
        if event.get("type") == "ball":
            seq = int(event.get("seq", 0))
            if seq <= last_sent_seq:
                return last_sent_seq
            # Gap recovery guard: if live event skipped a seq (e.g. out-of-order publish or
            # queue overflow), backfill missing deliveries from DB in ascending order first.
            if seq > last_sent_seq + 1:
                async with session_factory() as db:
                    gap_q = await db.execute(
                        select(Ball)
                        .where(
                            Ball.match_id == match_id,
                            Ball.seq > last_sent_seq,
                            Ball.seq < seq,
                        )
                        .order_by(Ball.seq.asc())
                    )
                    for gap_ball in gap_q.scalars().all():
                        await websocket.send_json(ball_to_ws_payload(gap_ball))
                        last_sent_seq = gap_ball.seq
            await websocket.send_json(event)
            return seq
        await websocket.send_json(event)
        return last_sent_seq

    @staticmethod
    async def _drain_client_messages(websocket: WebSocket) -> None:
        try:
            while True:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_json({"type": "pong"})
        except Exception:
            return


ws_manager = WebSocketManager()
