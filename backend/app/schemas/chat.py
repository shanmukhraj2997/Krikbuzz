"""Fan chat schemas."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, Field


class ChatCreateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)


class ChatMessageOut(BaseModel):
    id: str
    user_id: str
    user_name: str
    match_id: str
    text: str
    moderation_status: str
    created_at: datetime


class ChatListResponse(BaseModel):
    messages: List[ChatMessageOut]
