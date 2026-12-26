"""Ask the Match (Krikbuzz AI) endpoint."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.ask_service import ask_the_match
from app.database.session import get_db
from app.models.match import Match
from app.schemas.ai import AskRequest, AskResponse

router = APIRouter(prefix="/api/matches", tags=["ai"])


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_match(
    match_id: str,
    payload: AskRequest,
    db: AsyncSession = Depends(get_db),
):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    answer = await ask_the_match(db, match_id, payload.question)
    return AskResponse(answer=answer)
