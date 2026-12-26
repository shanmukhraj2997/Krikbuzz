"""Tests for predictions: uniqueness, over-start locking, exact (10) & adjacent (3) scoring, leaderboard."""

import pytest

from app.services.ball_service import record_next_simulated_ball


async def _create_fan(client, email, name):
    r = await client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password123", "name": name},
    )
    assert r.status_code == 201
    return r.json()["token"]


@pytest.mark.asyncio
async def test_duplicate_prediction_rejected_and_locking_enforced(client, db_session):
    token = await _create_fan(client, "pred1@example.com", "Rohan")
    headers = {"Authorization": f"Bearer {token}"}

    first = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers=headers,
    )
    assert first.status_code == 201

    # Duplicate prediction for same (user, match, innings, over) rejected with 409
    dup = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers=headers,
    )
    assert dup.status_code == 409

    # Start over 1 by recording ball 1
    await record_next_simulated_ball(db_session, "demo", forced_outcome="single")

    # Another fan trying to predict over 1 AFTER it started must be rejected (locked)
    token2 = await _create_fan(client, "pred2@example.com", "Meera")
    locked = await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers={"Authorization": f"Bearer {token2}"},
    )
    assert locked.status_code == 409


@pytest.mark.asyncio
async def test_exact_adjacent_and_zero_scoring_and_leaderboard(client, db_session):
    t_exact = await _create_fan(client, "exact@example.com", "Exact Fan")
    t_adj = await _create_fan(client, "adj@example.com", "Adjacent Fan")
    t_miss = await _create_fan(client, "miss@example.com", "Miss Fan")

    # Over 1 will total 1 + 1 + 0 + 0 + 0 + 0 = 2 runs -> bucket "0-5"
    await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers={"Authorization": f"Bearer {t_exact}"},
    )
    await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers={"Authorization": f"Bearer {t_adj}"},
    )
    await client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers={"Authorization": f"Bearer {t_miss}"},
    )

    for outcome in ["single", "single", "dot", "dot", "dot", "dot"]:
        await record_next_simulated_ball(db_session, "demo", forced_outcome=outcome)

    lb_resp = await client.get("/api/matches/demo/leaderboard")
    assert lb_resp.status_code == 200
    lb = lb_resp.json()["leaderboard"]
    by_name = {row["name"]: row for row in lb}
    assert by_name["Exact Fan"]["points"] == 10
    assert by_name["Exact Fan"]["correct_predictions"] == 1
    assert by_name["Adjacent Fan"]["points"] == 3
    assert by_name["Miss Fan"]["points"] == 0
    assert lb[0]["name"] == "Exact Fan"
    assert lb[0]["rank"] == 1
