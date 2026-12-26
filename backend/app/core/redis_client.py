"""Redis client manager with safe logging, long-lived Pub/Sub client, and production policy."""

import logging
import re
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional

from redis.asyncio import Redis

from app.core.config import settings

logger = logging.getLogger(__name__)

# Atomic sliding-window rate limiter in Lua:
# KEYS[1] = sorted-set key
# ARGV[1] = now (epoch seconds float)
# ARGV[2] = window_seconds
# ARGV[3] = max allowed requests
# ARGV[4] = unique member id
# Returns 1 if allowed, 0 if rate-limited.
_SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
local cutoff = now - window

redis.call('ZREMRANGEBYSCORE', key, '-inf', cutoff)
local count = redis.call('ZCARD', key)
if count >= limit then
    return 0
end
redis.call('ZADD', key, now, member)
redis.call('EXPIRE', key, math.ceil(window) + 2)
return 1
"""


def sanitize_redis_error(exc: Exception) -> str:
    """Redact any credentials or URLs from exception strings before logging."""
    msg = re.sub(r"rediss?://[^\s'\"]+", "redis://<redacted>", str(exc))
    msg = re.sub(r"://[^@\s]+@", "://***:***@", msg)
    return msg


class RedisManager:
    """
    Manages two dedicated async Redis clients:
      - `client`: short timeouts (2s) for fast commands, Lua rate-limiting, and PUBLISH.
      - `pubsub_client`: no read timeout (`socket_timeout=None`) + keepalive for long-lived
        WebSocket Pub/Sub subscriptions across quiet periods.
    """

    def __init__(self) -> None:
        self._client: Optional[Redis] = None
        self._pubsub_client: Optional[Redis] = None
        self._available: bool = False
        self._degraded: bool = False
        self._rate_limit_sha: Optional[str] = None
        self._memory_windows: Dict[str, Deque[float]] = defaultdict(deque)

    @property
    def is_available(self) -> bool:
        return self._available and self._client is not None

    @property
    def is_degraded(self) -> bool:
        return self._degraded

    @property
    def client(self) -> Optional[Redis]:
        return self._client if self._available else None

    @property
    def pubsub_client(self) -> Optional[Redis]:
        return self._pubsub_client if self._available else None

    async def connect(self) -> None:
        if not settings.REDIS_URL:
            if settings.is_production:
                self._degraded = True
                logger.error(
                    "REDIS_URL is not configured in production; cross-instance Pub/Sub and "
                    "distributed rate limiting are unavailable (degraded single-instance mode)."
                )
            else:
                logger.warning(
                    "REDIS_URL not configured; using in-memory pub/sub and rate-limiting fallback."
                )
            self._available = False
            return

        try:
            cmd_client = Redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
                health_check_interval=30,
            )
            await cmd_client.ping()
            sha = await cmd_client.script_load(_SLIDING_WINDOW_LUA)

            # Separate client for Pub/Sub: no read timeout so quiet channels stay alive indefinitely
            sub_client = Redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=None,
                socket_keepalive=True,
                health_check_interval=30,
            )

            self._client = cmd_client
            self._pubsub_client = sub_client
            self._rate_limit_sha = sha
            self._available = True
            self._degraded = False
            logger.info("Connected to Redis successfully.")
        except Exception as exc:
            safe_err = sanitize_redis_error(exc)
            self._client = None
            self._pubsub_client = None
            self._rate_limit_sha = None
            self._available = False
            if settings.is_production:
                self._degraded = True
                logger.error(
                    "Redis connection failed in production (%s); cross-instance Pub/Sub and "
                    "distributed rate limiting are unavailable (degraded single-instance mode).",
                    safe_err,
                )
            else:
                logger.warning(
                    "Redis unavailable (%s). Using in-memory fallback (single-process mode only).",
                    safe_err,
                )

    async def close(self) -> None:
        for c in (self._pubsub_client, self._client):
            if c is not None:
                try:
                    await c.aclose()
                except Exception:
                    pass
        self._client = None
        self._pubsub_client = None
        self._rate_limit_sha = None
        self._available = False
        self._degraded = False

    async def check_rate_limit(self, key: str, limit: int, window_seconds: int) -> bool:
        """Atomic sliding-window rate limiter. Returns True if allowed, False if limit exceeded."""
        if self.is_available and self._client is not None:
            now = time.time()
            member = f"{now:.6f}-{time.monotonic_ns()}"
            try:
                if self._rate_limit_sha:
                    allowed = await self._client.evalsha(
                        self._rate_limit_sha, 1, key, now, window_seconds, limit, member
                    )
                else:
                    allowed = await self._client.eval(
                        _SLIDING_WINDOW_LUA, 1, key, now, window_seconds, limit, member
                    )
                return int(allowed) == 1
            except Exception as exc:
                logger.warning(
                    "Redis rate-limit Lua eval failed (%s); falling back locally.",
                    sanitize_redis_error(exc),
                )

        # Single-process in-memory sliding window (no awaits inside critical section)
        now_m = time.monotonic()
        dq = self._memory_windows[key]
        cutoff = now_m - window_seconds
        while dq and dq[0] <= cutoff:
            dq.popleft()
        if len(dq) >= limit:
            return False
        dq.append(now_m)
        return True

    def reset_memory_limits(self) -> None:
        """Reset in-memory fallback windows (useful in tests)."""
        self._memory_windows.clear()

    async def set_json_cache(self, key: str, value: str, ttl_seconds: int = 30) -> None:
        if self.is_available and self._client is not None:
            try:
                await self._client.set(key, value, ex=ttl_seconds)
            except Exception:
                pass

    async def get_json_cache(self, key: str) -> Optional[str]:
        if self.is_available and self._client is not None:
            try:
                return await self._client.get(key)
            except Exception:
                return None
        return None


redis_manager = RedisManager()
