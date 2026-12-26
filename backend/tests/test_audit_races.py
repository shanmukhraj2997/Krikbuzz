"""Audit regression & concurrency tests covering race conditions, edge cases, and contract strictness."""

import asyncio
from unittest.mock import patch

import pytest

from app.ai.commentary_service import CommentaryService
from app.ai.moderation_service import moderate_chat_message
from app.ai.provider import BaseAIProvider
from app.database.session import AsyncSessionLocal
from app.services.ball_service import record_next_simulated_ball
from app.services.scoring_service import ball_to_ws_payload
from app.websocket.manager import WebSocketManager
from app.websocket.pubsub import event_pubsub


async def _signup(client, email, name):
    r = await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "name": name},
    )
    assert r.status_code == 201
    return r.json()["token"]


@pytest.mark.asyncio
async def test_concurrent_duplicate_predictions_allow_exactly_one(client):
    token = await _signup(client, "racepred@example.com", "Racer")
    headers = {"Authorization": f"Bearer {token}"}

    async def _submit():
        return await client.post(
            "/api/matches/demo/predictions",
            json={"innings": 1, "over": 1, "bucket": "6-10"},
            headers=headers,
        )

    responses = await asyncio.gather(*[_submit() for _ in range(5)])
    codes = sorted(r.status_code for r in responses)
    assert codes == [201, 409, 409, 409, 409], f"Unexpected status codes: {codes}"


@pytest.mark.asyncio
async def test_concurrent_prediction_vs_simulator_lock_invariant(client):
    token = await _signup(client, "vs_sim@example.com", "Predictor")
    headers = {"Authorization": f"Bearer {token}"}

    async def _sim_ball():
        async with AsyncSessionLocal() as db:
            return await record_next_simulated_ball(db, "demo", forced_outcome="single")

    async def _predict():
        return await client.post(
            "/api/matches/demo/predictions",
            json={"innings": 1, "over": 1, "bucket": "0-5"},
            headers=headers,
        )

    sim_res, pred_res = await asyncio.gather(_sim_ball(), _predict())
    assert sim_res.seq == 1
    assert pred_res.status_code in (201, 409)

    # After over 1 has definitely started, ANY new prediction for over 1 MUST return 409
    late_token = await _signup(client, "late@example.com", "Late Fan")
    late_resp = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers={"Authorization": f"Bearer {late_token}"},
    )
    assert late_resp.status_code == 409


@pytest.mark.asyncio
async def test_prediction_scoring_includes_extras_and_innings_cycle_keeps_global_seq(client, db_session):
    token = await _signup(client, "extras@example.com", "Extras Fan")
    headers = {"Authorization": f"Bearer {token}"}

    # Predict 11+ for Over 1. Bowler bowls 2 wides (2r) + 6 legal singles (6r) + 1 four instead of last single (11r total)
    p = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers=headers,
    )
    assert p.status_code == 201

    outcomes = ["wide", "wide", "single", "single", "single", "single", "single", "four"]
    # 2 wides (2) + 5 singles (5) + 1 four (4) = 11 runs -> bucket "11+" -> 10 pts!
    for o in outcomes:
        await record_next_simulated_ball(db_session, "demo", forced_outcome=o)

    mine = await client.get("/api/matches/demo/predictions/me", headers=headers)
    assert mine.status_code == 200
    pred = mine.json()["predictions"][0]
    assert pred["actual_runs"] == 11
    assert pred["points"] == 10

    # Record 10 wickets to force innings cycle -> verify next_seq keeps increasing globally into innings 2
    for _ in range(10):
        await record_next_simulated_ball(db_session, "demo", forced_outcome="wicket")
    b_inn2 = await record_next_simulated_ball(db_session, "demo", forced_outcome="six")
    assert b_inn2.innings == 2
    assert b_inn2.over == 1
    assert b_inn2.seq == len(outcomes) + 11  # strictly increasing across innings cycle


@pytest.mark.asyncio
async def test_concurrent_chat_burst_enforces_five_per_ten_seconds(client):
    token = await _signup(client, "burst@example.com", "Burst Fan")
    headers = {"Authorization": f"Bearer {token}"}

    async def _send(i):
        return await client.post(
            "/api/matches/demo/chat",
            json={"text": f"Cheer #{i}"},
            headers=headers,
        )

    responses = await asyncio.gather(*[_send(i) for i in range(10)])
    codes = sorted(r.status_code for r in responses)
    assert codes.count(201) == 5, f"Expected 5 allowed, got {codes}"
    assert codes.count(429) == 5, f"Expected 5 rate-limited, got {codes}"


@pytest.mark.asyncio
async def test_ws_gap_recovery_and_deduplication_during_live_stream(db_session):
    sent = []

    class _FakeWS:
        async def send_json(self, payload):
            sent.append(payload)

    # Persist balls 1..5 in DB
    balls = []
    for o in ["dot", "single", "double", "four", "six"]:
        balls.append(await record_next_simulated_ball(db_session, "demo", forced_outcome=o))

    ws = _FakeWS()
    last_seq = 1
    # Duplicate seq=2 (or older seq=1) must be dropped
    last_seq = await WebSocketManager._send_if_new(
        ws, "demo", {"type": "ball", "seq": 1}, last_seq, AsyncSessionLocal
    )
    assert last_seq == 1 and sent == []

    # Out-of-order jump straight to seq=5 must backfill 2, 3, 4 from DB first!
    event_5 = balls[4].model_dump(mode="json")
    last_seq = await WebSocketManager._send_if_new(
        ws, "demo", event_5, last_seq, AsyncSessionLocal
    )
    assert [m["seq"] for m in sent] == [2, 3, 4, 5]
    assert last_seq == 5


@pytest.mark.asyncio
async def test_admin_invalid_outcome_rejected_with_422(client):
    login = await client.post(
        "/api/auth/login",
        json={"email": "admin@krikbuzz.test", "password": "AdminPass123!"},
    )
    admin_token = login.json()["token"]
    bad = await client.post(
        "/api/matches/demo/simulate",
        json={"outcome": "super_mega_hundred"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bad.status_code == 422


class _StringFalseModerationProvider(BaseAIProvider):
    name = "test_str_false"

    async def generate(self, prompt: str, system_prompt: str = "", max_tokens: int = 80, temperature: float = 0.0) -> str:
        return '{"allowed": "false", "reason": "Toxic content"}'


@pytest.mark.asyncio
async def test_moderation_parses_string_false_as_rejected():
    with patch("app.ai.moderation_service.get_ai_provider", return_value=_StringFalseModerationProvider()):
        res = await moderate_chat_message("bad text")
    assert res.allowed is False
    assert res.source == "ai"


class _MalformedCommentaryProvider(BaseAIProvider):
    name = "test_bad_commentary"

    async def generate(self, prompt: str, system_prompt: str = "", max_tokens: int = 256, temperature: float = 0.2) -> str:
        return '[{"seq": "NOT_AN_INT", "commentary": "broken"}]'


@pytest.mark.asyncio
async def test_commentary_malformed_json_stays_pending(client, db_session):
    await record_next_simulated_ball(db_session, "demo", forced_outcome="four")
    svc = CommentaryService()
    with patch("app.ai.commentary_service.get_ai_provider", return_value=_MalformedCommentaryProvider()):
        await svc._process_batch(AsyncSessionLocal, [("demo", 1)])
    assert svc.failed_count == 1
    r = await client.get("/api/matches/demo/balls?since=0")
    assert r.json()["balls"][0]["commentary_status"] == "pending"


class _HallucinatingAskProvider(BaseAIProvider):
    name = "test_hallucinator"

    async def generate(self, prompt: str, system_prompt: str = "", max_tokens: int = 160, temperature: float = 0.0) -> str:
        return "The top scorer smashed 999 runs off 50 balls!"


@pytest.mark.asyncio
async def test_ask_the_match_blocks_hallucinated_numbers_and_reports_completed_over(client, db_session):
    # Complete Over 1 (6 dots -> 0 runs) and Over 2 (6 singles -> 6 runs)
    for _ in range(6):
        await record_next_simulated_ball(db_session, "demo", forced_outcome="dot")
    for _ in range(6):
        await record_next_simulated_ball(db_session, "demo", forced_outcome="single")

    # Last completed over MUST be Over 2 (6 runs), not Over 1!
    last_over = await client.post("/api/matches/demo/ask", json={"question": "What happened in the last over?"})
    assert last_over.status_code == 200
    assert "over 2" in last_over.json()["answer"].lower()
    assert "6 run" in last_over.json()["answer"].lower()

    # Hallucinated "999" from LLM must be rejected by grounding check and replaced with DB fact
    with patch("app.ai.ask_service.get_ai_provider", return_value=_HallucinatingAskProvider()):
        resp = await client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
    assert resp.status_code == 200
    assert "999" not in resp.json()["answer"]


@pytest.mark.asyncio
async def test_get_matches_returns_demo_with_scoreboard_fields(client):
    r = await client.get("/api/matches")
    assert r.status_code == 200
    matches = r.json()["matches"]
    assert any(m["id"] == "demo" for m in matches)
    demo = next(m for m in matches if m["id"] == "demo")
    for key in (
        "team_a", "team_b", "runs", "wickets", "overs", "run_rate",
        "current_innings", "current_batter", "current_bowler", "last_six_balls", "status",
    ):
        assert key in demo
