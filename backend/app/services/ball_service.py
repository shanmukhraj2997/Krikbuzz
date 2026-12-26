"""Atomic ball creation, DB commit before publish, prediction scoring, and commentary queueing."""

import logging
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.commentary_service import commentary_service
from app.core.config import settings
from app.database.locks import get_sqlite_match_lock
from app.models.ball import Ball
from app.models.match import Match
from app.schemas.ball import BallOut
from app.services.prediction_service import score_completed_over
from app.services.scoring_service import ball_to_schema, ball_to_ws_payload
from app.simulator.cricket_engine import CricketSimulationEngine
from app.websocket.pubsub import event_pubsub

logger = logging.getLogger(__name__)

_engine = CricketSimulationEngine()


async def ensure_demo_match(db: AsyncSession) -> Match:
    """Create the always-live demo match if it does not already exist."""
    match = await db.get(Match, settings.DEMO_MATCH_ID)
    if match is None:
        match = Match(
            id=settings.DEMO_MATCH_ID,
            title=settings.DEMO_MATCH_TITLE,
            team_a=settings.DEMO_TEAM_A,
            team_b=settings.DEMO_TEAM_B,
            status="live",
            current_innings=1,
            current_over=1,
            next_seq=1,
        )
        db.add(match)
        await db.commit()
        await db.refresh(match)
        logger.info("Initialized demo match '%s'", match.id)
    return match


async def record_next_simulated_ball(
    db: AsyncSession,
    match_id: str,
    forced_outcome: Optional[str] = None,
) -> BallOut:
    """
    Atomically allocate sequence number, generate delivery, persist to DB,
    commit BEFORE broadcasting over WebSockets, score completed over predictions,
    and enqueue asynchronous AI commentary (non-blocking).
    """
    if settings.is_postgres:
        return await _record_ball_atomic(db, match_id, forced_outcome)
    async with get_sqlite_match_lock():
        return await _record_ball_atomic(db, match_id, forced_outcome)


async def _record_ball_atomic(
    db: AsyncSession,
    match_id: str,
    forced_outcome: Optional[str] = None,
) -> BallOut:
    # Lock match row on PostgreSQL so concurrent simulators/admins cannot duplicate seq
    stmt = select(Match).where(Match.id == match_id)
    if settings.is_postgres:
        stmt = stmt.with_for_update()
    result = await db.execute(stmt)
    match = result.scalar_one_or_none()
    if match is None:
        raise LookupError(f"Match '{match_id}' not found.")

    innings_balls_q = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id, Ball.innings == match.current_innings)
        .order_by(Ball.seq.asc())
    )
    innings_balls = list(innings_balls_q.scalars().all())

    delivery = _engine.generate_next_delivery(
        current_innings=match.current_innings,
        innings_balls=innings_balls,
        forced_outcome=forced_outcome,
    )

    allocated_seq = match.next_seq
    ball = Ball(
        match_id=match_id,
        seq=allocated_seq,
        innings=delivery.innings,
        over=delivery.over,
        ball_in_over=delivery.ball_in_over,
        batter=delivery.batter,
        bowler=delivery.bowler,
        runs_batter=delivery.runs_batter,
        runs_extras=delivery.runs_extras,
        total_runs=delivery.total_runs,
        extra_type=delivery.extra_type,
        is_legal=delivery.is_legal,
        is_wicket=delivery.is_wicket,
        wicket_type=delivery.wicket_type,
        ai_commentary=None,
        commentary_status="pending",
    )
    db.add(ball)

    # Atomic increment of next_seq and match progression
    await db.execute(
        update(Match)
        .where(Match.id == match_id)
        .values(
            next_seq=allocated_seq + 1,
            current_innings=delivery.next_innings,
            current_over=delivery.next_over,
            status="live",
        )
    )
    # Persist BEFORE publishing to WebSockets so reconnecting clients never see ghosts
    await db.commit()
    await db.refresh(ball)

    # Broadcast ball immediately (never wait on AI commentary!)
    ws_payload = ball_to_ws_payload(ball)
    await event_pubsub.publish(match_id, ws_payload)

    # Score any fan predictions if this delivery completed an over
    if delivery.completed_over is not None:
        comp_innings, comp_over = delivery.completed_over
        scored_count = await score_completed_over(db, match_id, comp_innings, comp_over)
        if scored_count > 0:
            await event_pubsub.publish(
                match_id,
                {
                    "type": "leaderboard_update",
                    "innings": comp_innings,
                    "over": comp_over,
                    "scored_predictions": scored_count,
                },
            )

    # Enqueue async AI commentary job (non-blocking)
    commentary_service.enqueue(match_id, ball.seq)

    return ball_to_schema(ball)
