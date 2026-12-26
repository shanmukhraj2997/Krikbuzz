"""Match scoreboard and ball replay endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import get_db
from app.models.ball import Ball
from app.models.match import Match
from app.schemas.ball import BallsListResponse
from app.schemas.match import MatchesListResponse, ScoreboardSummary
from app.services.scoring_service import ball_to_schema, derive_scoreboard

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchesListResponse)
async def list_matches(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Match).order_by(Match.created_at.asc()))
    matches = list(result.scalars().all())
    summaries = []
    for match in matches:
        balls_q = await db.execute(
            select(Ball).where(Ball.match_id == match.id).order_by(Ball.seq.asc())
        )
        balls = list(balls_q.scalars().all())
        summaries.append(derive_scoreboard(match, balls))
    return MatchesListResponse(matches=summaries)


@router.get("/{match_id}", response_model=ScoreboardSummary)
async def get_match(match_id: str, db: AsyncSession = Depends(get_db)):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    balls_q = await db.execute(
        select(Ball).where(Ball.match_id == match_id).order_by(Ball.seq.asc())
    )
    balls = list(balls_q.scalars().all())
    return derive_scoreboard(match, balls)


@router.get("/{match_id}/balls", response_model=BallsListResponse)
async def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    result = await db.execute(
        select(Ball)
        .where(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
    )
    balls = [ball_to_schema(b) for b in result.scalars().all()]
    return BallsListResponse(balls=balls)
