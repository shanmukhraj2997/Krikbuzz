"""Fan chat service: Redis rate limiting (5/10s), AI moderation, persistence, real-time broadcast."""

from typing import List

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.moderation_service import moderate_chat_message
from app.core.redis_client import redis_manager
from app.models.chat_message import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatMessageOut
from app.websocket.pubsub import event_pubsub

CHAT_RATE_LIMIT = 5
CHAT_RATE_WINDOW_SECONDS = 10


async def post_chat_message(
    db: AsyncSession,
    user: User,
    match_id: str,
    text: str,
) -> ChatMessageOut:
    """Validate rate limit & moderation BEFORE persisting or broadcasting."""
    match = await db.get(Match, match_id)
    if match is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    cleaned = text.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Chat message cannot be empty.",
        )

    # 1. Enforce Redis sliding-window rate limit: max 5 msgs per user per 10s per match
    rl_key = f"krikbuzz:ratelimit:chat:{match_id}:{user.id}"
    allowed = await redis_manager.check_rate_limit(
        key=rl_key,
        limit=CHAT_RATE_LIMIT,
        window_seconds=CHAT_RATE_WINDOW_SECONDS,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded: max {CHAT_RATE_LIMIT} messages every {CHAT_RATE_WINDOW_SECONDS} seconds.",
        )

    # 2. Moderate BEFORE storing or broadcasting (never persist rejected harmful content!)
    moderation = await moderate_chat_message(cleaned)
    if not moderation.allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Message rejected by moderation: {moderation.reason}",
        )

    # 3. Persist approved message
    msg = ChatMessage(
        user_id=user.id,
        match_id=match_id,
        text=cleaned,
        moderation_status="approved",
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)

    out = ChatMessageOut(
        id=msg.id,
        user_id=user.id,
        user_name=user.name,
        match_id=match_id,
        text=msg.text,
        moderation_status=msg.moderation_status,
        created_at=msg.created_at,
    )

    # 4. Fan-out via WebSocket pub/sub
    await event_pubsub.publish(
        match_id,
        {"type": "chat", "message": out.model_dump(mode="json")},
    )
    return out


async def list_chat_messages(
    db: AsyncSession,
    match_id: str,
    limit: int = 50,
) -> List[ChatMessageOut]:
    """Fetch recent approved messages in chronological order."""
    result = await db.execute(
        select(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .where(ChatMessage.match_id == match_id, ChatMessage.moderation_status == "approved")
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    )
    rows = list(result.all())
    rows.reverse()
    return [
        ChatMessageOut(
            id=msg.id,
            user_id=msg.user_id,
            user_name=user_name,
            match_id=msg.match_id,
            text=msg.text,
            moderation_status=msg.moderation_status,
            created_at=msg.created_at,
        )
        for msg, user_name in rows
    ]
