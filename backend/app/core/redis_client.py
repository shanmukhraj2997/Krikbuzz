"""Redis client manager with atomic Lua rate limiting and clean single-process fallback."""

import logging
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


class RedisManager:
    """Manages an optional async Redis connection plus an in-memory dev rate-limiter fallback."""

    def __init__(self) -> None:
        self._client: Optional[Redis] = None
        self._available: bool = False
        self._rate_limit_sha: Optional[str] = None
        self._memory_windows: Dict[str, Deque[float]] = defaultdict(deque)

    @property
    def is_available(self) -> bool:
        return self._available and self._client is not None

    @property
    def client(self) -> Optional[Redis]:
        return self._client if self._available else None

    async def connect(self) -> None:
        if not settings.REDIS_URL:
            logger.warning("REDIS_URL not configured; using in-memory pub/sub and rate-limiting fallback.")
            self._available = False
            return
        try:
            client = Redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            await client.ping()
            self._client = client
            self._rate_limit_sha = await client.script_load(_SLIDING_WINDOW_LUA)
            self._available = True
            logger.info("Connected to Redis at %s", settings.REDIS_URL)
        except Exception as exc:
            logger.warning(
                "Redis unavailable (%s). Using in-memory fallback (single-process mode only).",
                exc,
            )
            self._client = None
            self._rate_limit_sha = None
            self._available = False

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.aclose()
            except Exception:
                pass
        self._client = None
        self._rate_limit_sha = None
        self._available = False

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
                logger.warning("Redis rate-limit Lua eval failed (%s); falling back locally.", exc)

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
