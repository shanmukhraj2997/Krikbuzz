"""Tests for chat rate limiting (5/10s), AI moderation (422), Ask the Match anti-hallucination, and non-blocking commentary failure."""

from unittest.mock import patch

import pytest

from app.ai.ask_service import REFUSAL_MESSAGE
from app.ai.commentary_service import CommentaryService
from app.ai.provider import AIProviderError, BaseAIProvider
from app.database.session import AsyncSessionLocal
from app.services.ball_service import record_next_simulated_ball


async def _fan_headers(client, email, name="Chatter"):
    r = await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "name": name},
    )
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.mark.asyncio
async def test_chat_rate_limit_five_per_ten_seconds(client):
    headers = await _fan_headers(client, "rl@example.com")
    for i in range(5):
        r = await client.post(
            "/api/matches/demo/chat",
            json={"text": f"Great shot #{i + 1}!"},
            headers=headers,
        )
        assert r.status_code == 201

    blocked = await client.post(
        "/api/matches/demo/chat",
        json={"text": "One message too many"},
        headers=headers,
    )
    assert blocked.status_code == 429


@pytest.mark.asyncio
async def test_abusive_chat_rejected_with_422_and_not_stored(client):
    headers = await _fan_headers(client, "mod@example.com")
    rejected = await client.post(
        "/api/matches/demo/chat",
        json={"text": "You are a complete idiot and moron"},
        headers=headers,
    )
    assert rejected.status_code == 422

    # Ensure rejected content was NOT persisted
    history = await client.get("/api/matches/demo/chat")
    assert history.status_code == 200
    assert history.json()["messages"] == []

    # Legitimate cricket banter should pass cleanly
    ok = await client.post(
        "/api/matches/demo/chat",
        json={"text": "Let's crush this bowling attack! What a SIX!"},
        headers=headers,
    )
    assert ok.status_code == 201


@pytest.mark.asyncio
async def test_ask_the_match_grounded_and_refuses_unavailable_stats(client, db_session):
    await record_next_simulated_ball(db_session, "demo", forced_outcome="four")
    await record_next_simulated_ball(db_session, "demo", forced_outcome="six")
    await record_next_simulated_ball(db_session, "demo", forced_outcome="wicket")

    top = await client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
    assert top.status_code == 200
    assert "10" in top.json()["answer"] or "4" in top.json()["answer"] or "6" in top.json()["answer"]

    wk = await client.post("/api/matches/demo/ask", json={"question": "How many wickets have fallen?"})
    assert wk.status_code == 200
    assert "1" in wk.json()["answer"]

    # Unsupported external/historical question must return honest refusal
    unsupported = await client.post(
        "/api/matches/demo/ask",
        json={"question": "What is the weather forecast and stadium capacity tomorrow?"},
    )
    assert unsupported.status_code == 200
    assert unsupported.json()["answer"] == REFUSAL_MESSAGE

    # Unknown player not present in match DB must return honest refusal (not team total!)
    unknown_player = await client.post(
        "/api/matches/demo/ask",
        json={"question": "How many runs did S. Tendulkar score?"},
    )
    assert unknown_player.status_code == 200
    assert unknown_player.json()["answer"] == REFUSAL_MESSAGE


class _SlowProvider(BaseAIProvider):
    name = "slow_test"

    async def generate(self, prompt: str, system_prompt: str = "", max_tokens: int = 256, temperature: float = 0.2) -> str:
        import asyncio
        await asyncio.sleep(2.5)
        return '[{"seq": 1, "commentary": "Delayed FOUR off the middle of the bat!"}]'


@pytest.mark.asyncio
async def test_slow_ai_commentary_does_not_block_live_ball_delivery(client, db_session):
    import asyncio
    import time

    svc = CommentaryService()
    t0 = time.perf_counter()
    ball = await record_next_simulated_ball(db_session, "demo", forced_outcome="four")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert ball.seq == 1
    assert elapsed_ms < 500.0, f"Ball delivery took too long: {elapsed_ms:.1f}ms"

    # Now process the slow 2.5s AI commentary asynchronously while another ball is delivered immediately
    with patch("app.ai.commentary_service.get_ai_provider", return_value=_SlowProvider()):
        commentary_task = asyncio.create_task(svc._process_batch(AsyncSessionLocal, [("demo", 1)]))
        await asyncio.sleep(0.05)
        t1 = time.perf_counter()
        ball2 = await record_next_simulated_ball(db_session, "demo", forced_outcome="six")
        elapsed2_ms = (time.perf_counter() - t1) * 1000.0
        assert ball2.seq == 2
        assert elapsed2_ms < 500.0, f"Second ball was blocked by slow AI commentary: {elapsed2_ms:.1f}ms"
        await commentary_task

    resp = await client.get("/api/matches/demo/balls?since=0")
    by_seq = {b["seq"]: b for b in resp.json()["balls"]}
    assert by_seq[1]["commentary_status"] == "done"
    assert by_seq[1]["ai_commentary"] == "Delayed FOUR off the middle of the bat!"
    assert by_seq[2]["commentary_status"] == "pending"


class _FailingProvider(BaseAIProvider):
    name = "failing_test"

    async def generate(self, prompt: str, system_prompt: str = "", max_tokens: int = 256, temperature: float = 0.2) -> str:
        raise AIProviderError("Rate limited", status_code=429)


@pytest.mark.asyncio
async def test_commentary_failure_does_not_interrupt_ball_feed(client, db_session):
    ball1 = await record_next_simulated_ball(db_session, "demo", forced_outcome="six")
    assert ball1.seq == 1
    assert ball1.commentary_status == "pending"

    svc = CommentaryService()
    with patch("app.ai.commentary_service.get_ai_provider", return_value=_FailingProvider()):
        await svc._process_batch(AsyncSessionLocal, [("demo", 1)])

    # Ball stays intact and commentary remains 'pending' (not falsely marked done)
    resp = await client.get("/api/matches/demo/balls?since=0")
    assert resp.status_code == 200
    balls = resp.json()["balls"]
    assert len(balls) == 1
    assert balls[0]["seq"] == 1
    assert balls[0]["commentary_status"] == "pending"
    assert balls[0]["ai_commentary"] is None
    assert svc.failed_count == 1
