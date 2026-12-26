"""Pub/Sub event bus supporting long-lived Redis Pub/Sub and explicit production-degraded handling."""

import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, Dict, Set

from app.core.config import settings
from app.core.redis_client import redis_manager, sanitize_redis_error

logger = logging.getLogger(__name__)


def match_channel(match_id: str) -> str:
    return f"krikbuzz:match:{match_id}:events"


class EventPubSub:
    """Broadcasts match events via Redis Pub/Sub when available, or local asyncio queues."""

    def __init__(self) -> None:
        self._local_subscribers: Dict[str, Set[asyncio.Queue[Dict[str, Any]]]] = defaultdict(set)
        self._redis_listener_tasks: Dict[str, asyncio.Task] = {}
        self._redis_ready_events: Dict[str, asyncio.Event] = {}

    async def publish(self, match_id: str, event: Dict[str, Any]) -> None:
        """Publish an event to every subscriber across instances."""
        payload = json.dumps(event, default=str)
        if redis_manager.is_available and redis_manager.client is not None:
            try:
                await redis_manager.client.publish(match_channel(match_id), payload)
                return
            except Exception as exc:
                safe_err = sanitize_redis_error(exc)
                if settings.is_production:
                    logger.error(
                        "Redis publish failed in production (%s); cross-instance Pub/Sub degraded "
                        "(delivering to local instance subscribers only).",
                        safe_err,
                    )
                else:
                    logger.warning("Redis publish failed (%s); delivering locally.", safe_err)
        elif settings.is_production:
            logger.error(
                "Cross-instance Redis Pub/Sub unavailable in production; delivering locally only (degraded mode)."
            )

        # Local fan-out
        for q in list(self._local_subscribers.get(match_id, ())):
            self._safe_put(q, event)

    async def subscribe(self, match_id: str) -> asyncio.Queue[Dict[str, Any]]:
        """
        Subscribe a client queue BEFORE fetching replay history.
        When Redis is active, awaits confirmation that the Redis SUBSCRIBE handshake
        succeeded so zero live events can slip into the subscribe->replay gap.
        """
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=500)
        self._local_subscribers[match_id].add(queue)

        if redis_manager.is_available:
            ready = self._redis_ready_events.get(match_id)
            if match_id not in self._redis_listener_tasks:
                ready = asyncio.Event()
                self._redis_ready_events[match_id] = ready
                self._redis_listener_tasks[match_id] = asyncio.create_task(
                    self._listen_redis_channel(match_id, ready),
                    name=f"redis-sub-{match_id}",
                )
            if ready is not None:
                try:
                    await asyncio.wait_for(ready.wait(), timeout=3.0)
                except asyncio.TimeoutError:
                    logger.warning("Timed out waiting for Redis subscription on %s", match_id)
        return queue

    async def unsubscribe(self, match_id: str, queue: asyncio.Queue[Dict[str, Any]]) -> None:
        subs = self._local_subscribers.get(match_id)
        if subs and queue in subs:
            subs.remove(queue)
        if subs is not None and len(subs) == 0:
            self._local_subscribers.pop(match_id, None)
            self._redis_ready_events.pop(match_id, None)
            task = self._redis_listener_tasks.pop(match_id, None)
            if task is not None:
                task.cancel()

    async def _listen_redis_channel(self, match_id: str, ready: asyncio.Event) -> None:
        # Use the dedicated long-lived Pub/Sub client (socket_timeout=None)
        client = redis_manager.pubsub_client or redis_manager.client
        if client is None:
            ready.set()
            return
        pubsub = client.pubsub()
        channel = match_channel(match_id)
        try:
            await pubsub.subscribe(channel)
            ready.set()
            logger.info("Subscribed to Redis channel %s", channel)
            async for message in pubsub.listen():
                if message.get("type") != "message":
                    continue
                raw = message.get("data")
                try:
                    event = json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    continue
                for q in list(self._local_subscribers.get(match_id, ())):
                    self._safe_put(q, event)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.warning(
                "Redis listener for %s stopped: %s",
                channel,
                sanitize_redis_error(exc),
            )
        finally:
            ready.set()
            try:
                await pubsub.unsubscribe(channel)
                await pubsub.aclose()
            except Exception:
                pass
            self._redis_listener_tasks.pop(match_id, None)
            self._redis_ready_events.pop(match_id, None)

    @staticmethod
    def _safe_put(queue: asyncio.Queue[Dict[str, Any]], event: Dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass

    async def close(self) -> None:
        for task in list(self._redis_listener_tasks.values()):
            task.cancel()
        self._redis_listener_tasks.clear()
        self._redis_ready_events.clear()
        self._local_subscribers.clear()


event_pubsub = EventPubSub()
