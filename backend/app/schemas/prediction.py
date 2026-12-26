"""Prediction and leaderboard schemas."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

BucketType = Literal["0-5", "6-10", "11+"]


class PredictionCreateRequest(BaseModel):
    innings: int = Field(..., ge=1)
    over: int = Field(..., ge=1)
    bucket: BucketType


class PredictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    match_id: str
    innings: int
    over: int
    bucket: str
    points: Optional[int] = None
    actual_runs: Optional[int] = None
    created_at: datetime


class PredictionListResponse(BaseModel):
    predictions: List[PredictionOut]


class LeaderboardEntry(BaseModel):
    rank: int
    user_id: str
    name: str
    points: int
    correct_predictions: int
    total_predictions: int


class LeaderboardResponse(BaseModel):
    leaderboard: List[LeaderboardEntry]
