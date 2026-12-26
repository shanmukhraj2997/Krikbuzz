"""Pure cricket scoring math and scoreboard derivation from stored Ball records."""

from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.models.ball import Ball
from app.models.match import Match
from app.schemas.ball import BallOut
from app.schemas.match import ScoreboardSummary

BUCKET_ORDER = ["0-5", "6-10", "11+"]


def format_overs(legal_balls: int) -> str:
    """Convert legal delivery count to cricket overs notation (e.g. 63 -> '10.3')."""
    if legal_balls <= 0:
        return "0.0"
    full_overs, rem = divmod(legal_balls, 6)
    return f"{full_overs}.{rem}"


def calculate_run_rate(total_runs: int, legal_balls: int) -> float:
    """Calculate run rate as (total_runs / legal_balls) * 6, rounded to 2 decimals."""
    if legal_balls <= 0:
        return 0.0
    return round((total_runs / legal_balls) * 6.0, 2)


def runs_to_bucket(runs: int) -> str:
    """Map an over's total runs to its prediction bucket."""
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def score_prediction_bucket(predicted_bucket: str, actual_runs: int) -> int:
    """
    Score a prediction using exact (10 pts) and adjacent (3 pts) bucket order.
    Bucket order: ['0-5', '6-10', '11+'].
    """
    actual_bucket = runs_to_bucket(actual_runs)
    if predicted_bucket not in BUCKET_ORDER:
        return 0
    diff = abs(BUCKET_ORDER.index(predicted_bucket) - BUCKET_ORDER.index(actual_bucket))
    if diff == 0:
        return 10
    if diff == 1:
        return 3
    return 0


def ball_to_schema(ball: Ball) -> BallOut:
    """Convert a Ball ORM record into the standardized WebSocket/API BallOut schema."""
    return BallOut(
        type="ball",
        seq=ball.seq,
        innings=ball.innings,
        over=ball.over,
        ball_in_over=ball.ball_in_over,
        runs_batter=ball.runs_batter,
        runs_extras=ball.runs_extras,
        total_runs=ball.total_runs,
        extra_type=ball.extra_type,
        is_legal=ball.is_legal,
        is_wicket=ball.is_wicket,
        wicket_type=ball.wicket_type,
        batter=ball.batter,
        bowler=ball.bowler,
        ai_commentary=ball.ai_commentary,
        commentary_status=ball.commentary_status,
        created_at=ball.created_at,
    )


def ball_to_ws_payload(ball: Ball) -> Dict:
    """Serialize a Ball into the exact JSON payload required for /ws."""
    data = ball_to_schema(ball).model_dump(mode="json")
    return data


def compute_innings_totals(balls: Sequence[Ball]) -> Dict[str, int | float | str]:
    """Derive official innings totals purely from stored Ball rows."""
    runs = sum(b.total_runs for b in balls)
    wickets = sum(1 for b in balls if b.is_wicket)
    legal_balls = sum(1 for b in balls if b.is_legal)
    return {
        "runs": runs,
        "wickets": wickets,
        "legal_balls": legal_balls,
        "overs": format_overs(legal_balls),
        "run_rate": calculate_run_rate(runs, legal_balls),
    }


def compute_batting_stats(balls: Sequence[Ball]) -> List[Dict]:
    """Aggregate batting figures per player strictly from stored Ball rows."""
    stats: Dict[str, Dict] = {}
    for b in balls:
        entry = stats.setdefault(
            b.batter,
            {"player": b.batter, "runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False},
        )
        entry["runs"] += b.runs_batter
        if b.is_legal:
            entry["balls"] += 1
        if b.runs_batter == 4:
            entry["fours"] += 1
        if b.runs_batter == 6:
            entry["sixes"] += 1
        if b.is_wicket:
            entry["out"] = True
    ranked = sorted(stats.values(), key=lambda x: (-x["runs"], x["balls"], x["player"]))
    for entry in ranked:
        entry["strike_rate"] = round((entry["runs"] / entry["balls"]) * 100.0, 1) if entry["balls"] else 0.0
    return ranked


def compute_bowling_stats(balls: Sequence[Ball]) -> List[Dict]:
    """Aggregate bowling figures per player strictly from stored Ball rows."""
    stats: Dict[str, Dict] = {}
    for b in balls:
        entry = stats.setdefault(
            b.bowler,
            {"player": b.bowler, "runs_conceded": 0, "legal_balls": 0, "wickets": 0},
        )
        entry["runs_conceded"] += b.total_runs
        if b.is_legal:
            entry["legal_balls"] += 1
        if b.is_wicket:
            entry["wickets"] += 1
    ranked = sorted(stats.values(), key=lambda x: (-x["wickets"], x["runs_conceded"], x["player"]))
    for entry in ranked:
        entry["overs"] = format_overs(entry["legal_balls"])
        entry["economy"] = calculate_run_rate(entry["runs_conceded"], entry["legal_balls"])
    return ranked


def determine_prediction_target(
    current_innings: int,
    current_over: int,
    innings_balls: Sequence[Ball],
) -> Tuple[int, int, bool]:
    """Determine which (innings, over) fans should currently predict."""
    has_started_current_over = any(b.over == current_over for b in innings_balls)
    if not has_started_current_over:
        return current_innings, current_over, True
    if current_over < settings.OVERS_PER_INNINGS:
        return current_innings, current_over + 1, True
    return current_innings + 1, 1, True


def derive_scoreboard(match: Match, match_balls: Sequence[Ball]) -> ScoreboardSummary:
    """Build the authoritative scoreboard snapshot from persisted Match + Ball rows."""
    innings_balls = [b for b in match_balls if b.innings == match.current_innings]
    totals = compute_innings_totals(innings_balls)

    # Batting/bowling team alternates every innings so the demo cycles seamlessly
    odd_innings = (match.current_innings % 2) == 1
    batting_team = match.team_a if odd_innings else match.team_b
    bowling_team = match.team_b if odd_innings else match.team_a

    # If even innings (chase), expose previous innings total + 1 as target
    target: Optional[int] = None
    if not odd_innings:
        prev_balls = [b for b in match_balls if b.innings == match.current_innings - 1]
        if prev_balls:
            target = sum(b.total_runs for b in prev_balls) + 1

    last_six = [ball_to_schema(b) for b in innings_balls[-6:]] if innings_balls else []
    current_batter = innings_balls[-1].batter if innings_balls else None
    current_bowler = innings_balls[-1].bowler if innings_balls else None

    # Best-effort non-striker from most recent other active batter in the innings
    non_striker: Optional[str] = None
    if innings_balls:
        dismissed = {b.batter for b in innings_balls if b.is_wicket}
        for b in reversed(innings_balls[:-1]):
            if b.batter != current_batter and b.batter not in dismissed:
                non_striker = b.batter
                break

    pred_innings, pred_over, pred_open = determine_prediction_target(
        match.current_innings,
        match.current_over,
        innings_balls,
    )

    return ScoreboardSummary(
        id=match.id,
        title=match.title,
        team_a=match.team_a,
        team_b=match.team_b,
        batting_team=batting_team,
        bowling_team=bowling_team,
        status=match.status,
        current_innings=match.current_innings,
        current_over=match.current_over,
        next_seq=match.next_seq,
        runs=int(totals["runs"]),
        wickets=int(totals["wickets"]),
        legal_balls=int(totals["legal_balls"]),
        overs=str(totals["overs"]),
        run_rate=float(totals["run_rate"]),
        current_batter=current_batter,
        non_striker=non_striker,
        current_bowler=current_bowler,
        target=target,
        prediction_innings=pred_innings,
        prediction_over=pred_over,
        prediction_window_open=pred_open,
        last_six_balls=last_six,
    )
