"""Match and scoreboard schemas."""

from typing import List, Optional

from pydantic import BaseModel

from app.schemas.ball import BallOut


class ScoreboardSummary(BaseModel):
    id: str
    title: str
    team_a: str
    team_b: str
    batting_team: str
    bowling_team: str
    status: str
    current_innings: int
    current_over: int
    next_seq: int
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    run_rate: float
    current_batter: Optional[str] = None
    non_striker: Optional[str] = None
    current_bowler: Optional[str] = None
    target: Optional[int] = None
    prediction_innings: int
    prediction_over: int
    prediction_window_open: bool
    last_six_balls: List[BallOut] = []


class MatchesListResponse(BaseModel):
    matches: List[ScoreboardSummary]
