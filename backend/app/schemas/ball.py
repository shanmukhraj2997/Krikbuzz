"""Ball and delivery event schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class BallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: str = "ball"
    seq: int
    innings: int
    over: int
    ball_in_over: int
    runs_batter: int
    runs_extras: int
    total_runs: int
    extra_type: Optional[str] = None
    is_legal: bool
    is_wicket: bool
    wicket_type: Optional[str] = None
    batter: str
    bowler: str
    ai_commentary: Optional[str] = None
    commentary_status: str = "pending"
    created_at: Optional[datetime] = None


class BallsListResponse(BaseModel):
    balls: List[BallOut]
