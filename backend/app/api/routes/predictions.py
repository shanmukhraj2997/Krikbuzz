"""Predictions and leaderboard endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.match import Match
from app.models.user import User
from app.schemas.prediction import (
    LeaderboardResponse,
    PredictionCreateRequest,
    PredictionListResponse,
    PredictionOut,
)
from app.services.prediction_service import (
    get_leaderboard,
    get_user_predictions,
    submit_prediction,
)

router = APIRouter(prefix="/api/matches", tags=["predictions"])


@router.post(
    "/{match_id}/predictions",
    response_model=PredictionOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_prediction(
    match_id: str,
    payload: PredictionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await submit_prediction(
        db=db,
        user=current_user,
        match_id=match_id,
        innings=payload.innings,
        over=payload.over,
        bucket=payload.bucket,
    )


@router.get("/{match_id}/predictions/me", response_model=PredictionListResponse)
async def my_predictions(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    preds = await get_user_predictions(db, match_id, current_user.id)
    return PredictionListResponse(predictions=preds)


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
async def match_leaderboard(match_id: str, db: AsyncSession = Depends(get_db)):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    entries = await get_leaderboard(db, match_id)
    return LeaderboardResponse(leaderboard=entries)
