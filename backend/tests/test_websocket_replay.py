"""Tests for live WebSocket delivery and gap-free reconnect replay (since=N)."""

import asyncio

from app.database.session import AsyncSessionLocal
from app.services.ball_service import record_next_simulated_ball


def test_websocket_receives_live_balls_and_replays_missed_balls_in_order(sync_client):
    async def _produce(outcomes):
        async with AsyncSessionLocal() as db:
            for out in outcomes:
                await record_next_simulated_ball(db, "demo", forced_outcome=out)

    # Seed balls 1..5 before client connects
    asyncio.run(_produce(["dot", "single", "double", "four", "six"]))

    # Client reconnects with since=2 -> must receive 3, 4, 5 in order before any live event
    with sync_client.websocket_connect("/ws?matchId=demo&since=2") as ws:
        replayed = [ws.receive_json() for _ in range(3)]
        assert [m["type"] for m in replayed] == ["ball", "ball", "ball"]
        assert [m["seq"] for m in replayed] == [3, 4, 5]
        # Verify exact required payload keys
        required_keys = {
            "type", "seq", "innings", "over", "ball_in_over",
            "runs_batter", "runs_extras", "total_runs",
            "is_legal", "is_wicket", "batter", "bowler", "ai_commentary",
        }
        assert required_keys.issubset(replayed[0].keys())

        # Now generate live balls 6 and 7 while client is connected
        asyncio.run(_produce(["single", "four"]))
        live = [ws.receive_json() for _ in range(2)]
        assert [m["seq"] for m in live] == [6, 7]
