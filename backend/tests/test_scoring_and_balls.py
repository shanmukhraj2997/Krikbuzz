"""Tests for cricket scoring accuracy, illegal deliveries, sequence ordering, and replay API."""

import pytest

from app.services.ball_service import record_next_simulated_ball
from app.services.scoring_service import calculate_run_rate, format_overs


def test_overs_notation_and_run_rate():
    assert format_overs(0) == "0.0"
    assert format_overs(5) == "0.5"
    assert format_overs(6) == "1.0"
    assert format_overs(63) == "10.3"
    assert calculate_run_rate(0, 0) == 0.0
    assert calculate_run_rate(36, 24) == 9.0
    assert calculate_run_rate(10, 4) == 15.0


@pytest.mark.asyncio
async def test_sequences_increase_and_illegal_deliveries_do_not_increment_legal_count(client, db_session):
    b1 = await record_next_simulated_ball(db_session, "demo", forced_outcome="four")
    b2 = await record_next_simulated_ball(db_session, "demo", forced_outcome="wide")
    b3 = await record_next_simulated_ball(db_session, "demo", forced_outcome="noball")
    b4 = await record_next_simulated_ball(db_session, "demo", forced_outcome="six")
    b5 = await record_next_simulated_ball(db_session, "demo", forced_outcome="wicket")

    assert [b1.seq, b2.seq, b3.seq, b4.seq, b5.seq] == [1, 2, 3, 4, 5]
    assert b1.is_legal is True and b1.ball_in_over == 1
    assert b2.is_legal is False and b2.extra_type == "wide" and b2.ball_in_over == 1
    assert b3.is_legal is False and b3.extra_type == "noball" and b3.ball_in_over == 1
    assert b4.is_legal is True and b4.ball_in_over == 2
    assert b5.is_legal is True and b5.ball_in_over == 3 and b5.is_wicket is True

    # Verify scoreboard derives official totals strictly from persisted balls
    expected_runs = b1.total_runs + b2.total_runs + b3.total_runs + b4.total_runs + b5.total_runs
    sb_resp = await client.get("/api/matches/demo")
    assert sb_resp.status_code == 200
    sb = sb_resp.json()
    assert sb["runs"] == expected_runs
    assert sb["wickets"] == 1
    assert sb["legal_balls"] == 3
    assert sb["overs"] == "0.3"
    assert sb["run_rate"] == calculate_run_rate(expected_runs, 3)


@pytest.mark.asyncio
async def test_balls_since_returns_ascending_order(client, db_session):
    for outcome in ["dot", "single", "double", "four", "six"]:
        await record_next_simulated_ball(db_session, "demo", forced_outcome=outcome)

    resp = await client.get("/api/matches/demo/balls?since=2")
    assert resp.status_code == 200
    balls = resp.json()["balls"]
    assert [b["seq"] for b in balls] == [3, 4, 5]
    assert [b["runs_batter"] for b in balls] == [2, 4, 6]
