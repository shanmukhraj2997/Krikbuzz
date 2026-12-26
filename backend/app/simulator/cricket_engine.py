"""Pure cricket ball generator with realistic squads, extras, wickets, and innings cycling."""

import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.models.ball import Ball

TEAM_A_BATTERS: List[str] = [
    "R. Sharma",
    "A. Verma",
    "S. Iyer",
    "H. Pandya",
    "T. Varma",
    "I. Kishan",
    "R. Jadeja",
    "D. Chahar",
    "J. Bumrah",
    "M. Siraj",
    "A. Singh",
]

TEAM_B_BATTERS: List[str] = [
    "V. Kohli",
    "F. Patel",
    "R. Patidar",
    "G. Maxwell",
    "D. Karthik",
    "K. Pandya",
    "W. Hasaranga",
    "H. Patel",
    "M. Shami",
    "Y. Chahal",
    "B. Kumar",
]

TEAM_A_BOWLERS: List[str] = ["J. Bumrah", "M. Siraj", "A. Singh", "H. Pandya", "R. Jadeja"]
TEAM_B_BOWLERS: List[str] = ["M. Shami", "B. Kumar", "H. Patel", "Y. Chahal", "G. Maxwell"]

WICKET_TYPES: List[str] = ["caught", "bowled", "lbw", "run out", "stumped"]

# Weighted outcome table tuned for exciting T20 broadcast rhythm
OUTCOMES: List[Tuple[str, float]] = [
    ("dot", 0.28),
    ("single", 0.30),
    ("double", 0.11),
    ("triple", 0.02),
    ("four", 0.12),
    ("six", 0.06),
    ("wide", 0.04),
    ("noball", 0.02),
    ("wicket", 0.05),
]


@dataclass(frozen=True)
class SimulatedDelivery:
    innings: int
    over: int
    ball_in_over: int
    batter: str
    bowler: str
    runs_batter: int
    runs_extras: int
    total_runs: int
    extra_type: Optional[str]
    is_legal: bool
    is_wicket: bool
    wicket_type: Optional[str]
    completed_over: Optional[Tuple[int, int]]  # (innings, over) if this ball completed the over
    next_innings: int
    next_over: int


class CricketSimulationEngine:
    """Stateless-friendly cricket engine deriving next delivery state from persisted history."""

    def __init__(self, rng: Optional[random.Random] = None) -> None:
        self._rng = rng or random.Random()

    def _squads_for_innings(self, innings: int) -> Tuple[List[str], List[str]]:
        if (innings % 2) == 1:
            return TEAM_A_BATTERS, TEAM_B_BOWLERS
        return TEAM_B_BATTERS, TEAM_A_BOWLERS

    def _reconstruct_state(
        self, current_innings: int, innings_balls: Sequence[Ball]
    ) -> Dict:
        batters, bowlers = self._squads_for_innings(current_innings)
        striker = batters[0]
        non_striker = batters[1]
        next_batter_idx = 2
        wickets = 0
        legal_balls = 0

        for b in innings_balls:
            if b.is_legal:
                legal_balls += 1
            if b.is_wicket:
                wickets += 1
                if next_batter_idx < len(batters):
                    striker = batters[next_batter_idx]
                    next_batter_idx += 1
                else:
                    striker = batters[0]
            else:
                if b.runs_batter % 2 == 1:
                    striker, non_striker = non_striker, striker
            # Rotate strike at end of each completed legal over
            if b.is_legal and b.ball_in_over == 6:
                striker, non_striker = non_striker, striker

        completed_overs = legal_balls // 6
        current_over = completed_overs + 1
        legal_in_over = legal_balls % 6
        bowler = bowlers[(current_over - 1) % len(bowlers)]

        return {
            "striker": striker,
            "non_striker": non_striker,
            "wickets": wickets,
            "legal_balls": legal_balls,
            "current_over": current_over,
            "legal_in_over": legal_in_over,
            "bowler": bowler,
        }

    def _pick_outcome(self) -> str:
        labels = [o[0] for o in OUTCOMES]
        weights = [o[1] for o in OUTCOMES]
        return self._rng.choices(labels, weights=weights, k=1)[0]

    def generate_next_delivery(
        self,
        current_innings: int,
        innings_balls: Sequence[Ball],
        forced_outcome: Optional[str] = None,
    ) -> SimulatedDelivery:
        """Compute the next realistic cricket delivery from the current innings ball history."""
        state = self._reconstruct_state(current_innings, innings_balls)
        over = state["current_over"]
        legal_in_over = state["legal_in_over"]
        batter = state["striker"]
        bowler = state["bowler"]

        outcome = forced_outcome or self._pick_outcome()
        valid_outcomes = {o[0] for o in OUTCOMES}
        if outcome not in valid_outcomes:
            raise ValueError(
                f"Invalid outcome '{outcome}'. Allowed: {', '.join(sorted(valid_outcomes))}."
            )

        runs_batter = 0
        runs_extras = 0
        extra_type: Optional[str] = None
        is_legal = True
        is_wicket = False
        wicket_type: Optional[str] = None

        if outcome == "dot":
            pass
        elif outcome == "single":
            runs_batter = 1
        elif outcome == "double":
            runs_batter = 2
        elif outcome == "triple":
            runs_batter = 3
        elif outcome == "four":
            runs_batter = 4
        elif outcome == "six":
            runs_batter = 6
        elif outcome == "wide":
            runs_extras = 1
            extra_type = "wide"
            is_legal = False
        elif outcome == "noball":
            runs_extras = 1
            runs_batter = self._rng.choices([0, 1, 4], weights=[0.5, 0.3, 0.2], k=1)[0]
            extra_type = "noball"
            is_legal = False
        elif outcome == "wicket":
            is_wicket = True
            wicket_type = self._rng.choice(WICKET_TYPES)
        else:
            runs_batter = 0

        total_runs = runs_batter + runs_extras
        ball_in_over = legal_in_over + (1 if is_legal else 0)
        new_wickets = state["wickets"] + (1 if is_wicket else 0)

        completed_over: Optional[Tuple[int, int]] = None
        next_innings = current_innings
        next_over = over

        if is_legal and ball_in_over == 6:
            completed_over = (current_innings, over)
            if over >= settings.OVERS_PER_INNINGS:
                next_innings = current_innings + 1
                next_over = 1
            else:
                next_over = over + 1
        elif new_wickets >= 10:
            # All out cycles to the next innings so the demo match runs continuously
            completed_over = (current_innings, over)
            next_innings = current_innings + 1
            next_over = 1

        return SimulatedDelivery(
            innings=current_innings,
            over=over,
            ball_in_over=ball_in_over,
            batter=batter,
            bowler=bowler,
            runs_batter=runs_batter,
            runs_extras=runs_extras,
            total_runs=total_runs,
            extra_type=extra_type,
            is_legal=is_legal,
            is_wicket=is_wicket,
            wicket_type=wicket_type,
            completed_over=completed_over,
            next_innings=next_innings,
            next_over=next_over,
        )
