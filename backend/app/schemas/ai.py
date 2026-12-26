"""Ask the Match AI schemas."""

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=400)


class AskResponse(BaseModel):
    answer: str
