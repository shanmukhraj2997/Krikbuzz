"""Fan chat endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatCreateRequest, ChatListResponse, ChatMessageOut
from app.services.chat_service import list_chat_messages, post_chat_message

router = APIRouter(prefix="/api/matches", tags=["chat"])


@router.get("/{match_id}/chat", response_model=ChatListResponse)
async def get_chat(
    match_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")
    messages = await list_chat_messages(db, match_id, limit=limit)
    return ChatListResponse(messages=messages)


@router.post(
    "/{match_id}/chat",
    response_model=ChatMessageOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_chat(
    match_id: str,
    payload: ChatCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await post_chat_message(
        db=db,
        user=current_user,
        match_id=match_id,
        text=payload.text,
    )
