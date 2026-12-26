"""Tests for Redis credential log redaction, long-lived Pub/Sub (>2s quiet), and production degraded policy."""

import asyncio
import json
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.redis_client import RedisManager, sanitize_redis_error
from app.websocket.pubsub import EventPubSub


def test_sanitize_redis_error_redacts_urls_and_passwords():
    err = Exception("Connection failed to rediss://default:supersecretpassword@example.upstash.io:6379")
    cleaned = sanitize_redis_error(err)
    assert "supersecretpassword" not in cleaned
    assert "example.upstash.io" not in cleaned
    assert "redis://<redacted>" in cleaned


@pytest.mark.asyncio
async def test_redis_connect_never_logs_url_or_password_on_success_or_failure(caplog, monkeypatch):
    secret_url = "rediss://default:top_secret_pw_999@my-host.upstash.io:6379"
    monkeypatch.setattr("app.core.redis_client.settings.REDIS_URL", secret_url)

    created_kwargs = []

    def _make_client(_url, **kwargs):
        created_kwargs.append(kwargs)
        c = MagicMock()
        c.ping = AsyncMock(return_value=True)
        c.script_load = AsyncMock(return_value="sha123")
        c.aclose = AsyncMock()
        return c

    mgr = RedisManager()
    with caplog.at_level(logging.DEBUG, logger="app.core.redis_client"):
        with patch("app.core.redis_client.Redis.from_url", side_effect=_make_client):
            await mgr.connect()

    log_text = "\n".join(r.getMessage() for r in caplog.records)
    assert "Connected to Redis successfully." in log_text
    assert "top_secret_pw_999" not in log_text
    assert "my-host.upstash.io" not in log_text
    assert "rediss://" not in log_text

    # Verify separate timeout config: command client=2s, pubsub client=None
    assert len(created_kwargs) == 2
    assert created_kwargs[0]["socket_timeout"] == 2
    assert created_kwargs[1]["socket_timeout"] is None
    assert created_kwargs[1]["socket_keepalive"] is True
    await mgr.close()

    # Failure case also must never leak credentials
    caplog.clear()
    failing_mgr = RedisManager()
    with caplog.at_level(logging.DEBUG, logger="app.core.redis_client"):
        with patch(
            "app.core.redis_client.Redis.from_url",
            side_effect=ConnectionError(f"Dial failed for {secret_url}"),
        ):
            await failing_mgr.connect()

    fail_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert "top_secret_pw_999" not in fail_logs
    assert "my-host.upstash.io" not in fail_logs


@pytest.mark.asyncio
async def test_production_mode_logs_error_and_marks_degraded_when_redis_unavailable(caplog, monkeypatch):
    monkeypatch.setattr("app.core.redis_client.settings.APP_ENV", "production")
    monkeypatch.setattr("app.core.redis_client.settings.REDIS_URL", "")

    mgr = RedisManager()
    with caplog.at_level(logging.ERROR, logger="app.core.redis_client"):
        await mgr.connect()

    assert mgr.is_available is False
    assert mgr.is_degraded is True
    assert any(
        r.levelno == logging.ERROR and "degraded" in r.getMessage().lower()
        for r in caplog.records
    )


@pytest.mark.asyncio
async def test_pubsub_subscription_stays_alive_across_quiet_period_over_two_seconds(monkeypatch):
    """Simulate a >2s quiet period on Pub/Sub listener, then publish and confirm delivery."""
    bus = EventPubSub()
    fake_pubsub_queue: asyncio.Queue = asyncio.Queue()
    unsubscribed = False

    class _FakePubSub:
        async def subscribe(self, _channel):
            return None

        async def listen(self):
            while True:
                item = await fake_pubsub_queue.get()
                if item is None:
                    break
                yield item

        async def unsubscribe(self, _channel):
            nonlocal unsubscribed
            unsubscribed = True

        async def aclose(self):
            return None

    fake_sub_client = MagicMock()
    fake_sub_client.pubsub.return_value = _FakePubSub()

    fake_cmd_client = MagicMock()

    async def _fake_publish(_channel, payload):
        await fake_pubsub_queue.put({"type": "message", "data": payload})

    fake_cmd_client.publish = AsyncMock(side_effect=_fake_publish)

    monkeypatch.setattr("app.websocket.pubsub.redis_manager._available", True)
    monkeypatch.setattr("app.websocket.pubsub.redis_manager._client", fake_cmd_client)
    monkeypatch.setattr("app.websocket.pubsub.redis_manager._pubsub_client", fake_sub_client)

    client_queue = await bus.subscribe("demo")
    # Wait > 2 seconds with zero messages to prove subscription does not time out
    await asyncio.sleep(2.3)
    assert client_queue.empty()
    assert unsubscribed is False

    # Now publish a delivery and confirm the long-lived listener delivers it
    await bus.publish("demo", {"type": "ball", "seq": 42})
    received = await asyncio.wait_for(client_queue.get(), timeout=1.0)
    assert received["type"] == "ball"
    assert received["seq"] == 42

    await bus.unsubscribe("demo", client_queue)
    await bus.close()
