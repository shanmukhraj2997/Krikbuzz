"""Prediction submission (race-safe locking), over-completion scoring, and leaderboard."""

from typing import List

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.locks import get_sqlite_match_lock
from app.models.ball import Ball
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import LeaderboardEntry, PredictionOut
from app.services.scoring_service import score_prediction_bucket


async def submit_prediction(
    db: AsyncSession,
    user: User,
    match_id: str,
    innings: int,
    over: int,
    bucket: str,
) -> PredictionOut:
    """
    Create a fan prediction for an upcoming over.
    Locks the parent Match row (SELECT ... FOR UPDATE on Postgres; shared asyncio lock on SQLite)
    so a concurrent simulator ball cannot start the over between our check and INSERT.
    Also enforces database-level uniqueness per (user, match, innings, over).
    """
    if settings.is_postgres:
        return await _submit_prediction_locked(db, user, match_id, innings, over, bucket)
    async with get_sqlite_match_lock():
        return await _submit_prediction_locked(db, user, match_id, innings, over, bucket)


async def _submit_prediction_locked(
    db: AsyncSession,
    user: User,
    match_id: str,
    innings: int,
    over: int,
    bucket: str,
) -> PredictionOut:
    stmt = select(Match).where(Match.id == match_id)
    if settings.is_postgres:
        stmt = stmt.with_for_update()
    result = await db.execute(stmt)
    match = result.scalar_one_or_none()
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    # Reject past/completed innings or overs even before checking Ball rows
    if innings < match.current_innings or (
        innings == match.current_innings and over < match.current_over
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Predictions are locked: innings {innings}, over {over} has already finished.",
        )

    # Reject once the first delivery of (innings, over) exists in DB
    first_ball_q = await db.execute(
        select(Ball.id)
        .where(Ball.match_id == match_id, Ball.innings == innings, Ball.over == over)
        .limit(1)
    )
    if first_ball_q.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Predictions are locked: innings {innings}, over {over} has already started.",
        )

    prediction = Prediction(
        user_id=user.id,
        match_id=match_id,
        innings=innings,
        over=over,
        bucket=bucket,
        points=None,
        actual_runs=None,
    )
    db.add(prediction)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already submitted a prediction for innings {innings}, over {over}.",
        )
    await db.refresh(prediction)
    return PredictionOut.model_validate(prediction)


async def score_completed_over(
    db: AsyncSession,
    match_id: str,
    innings: int,
    over: int,
) -> int:
    """
    Atomically score all unscored predictions for a completed (match_id, innings, over).
    Actual runs include both batter runs and extras from every delivery in that over.
    """
    runs_q = await db.execute(
        select(func.coalesce(func.sum(Ball.total_runs), 0)).where(
            Ball.match_id == match_id,
            Ball.innings == innings,
            Ball.over == over,
        )
    )
    actual_runs = int(runs_q.scalar_one())

    preds_stmt = select(Prediction).where(
        Prediction.match_id == match_id,
        Prediction.innings == innings,
        Prediction.over == over,
        Prediction.points.is_(None),
    )
    if settings.is_postgres:
        preds_stmt = preds_stmt.with_for_update()
    preds_q = await db.execute(preds_stmt)
    predictions = list(preds_q.scalars().all())
    if not predictions:
        return 0

    for pred in predictions:
        pred.actual_runs = actual_runs
        pred.points = score_prediction_bucket(pred.bucket, actual_runs)

    await db.commit()
    return len(predictions)


async def get_user_predictions(
    db: AsyncSession,
    match_id: str,
    user_id: str,
    limit: int = 25,
) -> List[PredictionOut]:
    result = await db.execute(
        select(Prediction)
        .where(Prediction.match_id == match_id, Prediction.user_id == user_id)
        .order_by(Prediction.created_at.desc())
        .limit(limit)
    )
    return [PredictionOut.model_validate(p) for p in result.scalars().all()]


async def get_leaderboard(db: AsyncSession, match_id: str, limit: int = 50) -> List[LeaderboardEntry]:
    """Return ranked fans ordered by total prediction points, then exact hits."""
    points_sum = func.coalesce(func.sum(Prediction.points), 0)
    correct_count = func.sum(case((Prediction.points == 10, 1), else_=0))
    total_count = func.count(Prediction.id)

    result = await db.execute(
        select(
            User.id,
            User.name,
            points_sum.label("points"),
            correct_count.label("correct_predictions"),
            total_count.label("total_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .where(Prediction.match_id == match_id)
        .group_by(User.id, User.name)
        .order_by(points_sum.desc(), correct_count.desc(), User.name.asc())
        .limit(limit)
    )
    rows = result.all()
    return [
        LeaderboardEntry(
            rank=idx,
            user_id=row.id,
            name=row.name,
            points=int(row.points or 0),
            correct_predictions=int(row.correct_predictions or 0),
            total_predictions=int(row.total_predictions or 0),
        )
        for idx, row in enumerate(rows, start=1)
    ]
