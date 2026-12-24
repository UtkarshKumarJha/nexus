"""What agents are rewarded for: winning, and small hints on the way there.

The hints are potential-based (Ng, Harada and Russell, 1999). A state is scored by how far ahead a
team is, and only the change of that score is paid. Over a match the discounted hints cancel out
exactly, so they can guide an agent but never make it prefer anything over winning. One team's
reward is always the other team's loss.
"""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import Kind, Outcome, Records, Team

type Parts = npt.NDArray[np.float64]

HINTS = ("base", "tower", "hero_hp", "deaths", "levels")
PARTS = ("win", *HINTS)
WEIGHTS = (0.30, 0.20, 0.05, 0.02, 0.02)  # of the hints; a win is worth 1


@njit
def standing(entities: Records, team: int, out: Parts) -> None:
    """How far ahead a team is, one number per hint. Positive is good, an even match is zero."""
    totals = np.zeros((2, len(WEIGHTS)))  # enemies, own team
    counts = np.zeros((2, len(WEIGHTS)))
    for unit in entities:
        own = int(unit["team"] == team)
        health = unit["hp"] / max(unit["max_hp"], 1.0)
        if unit["kind"] == Kind.BASE:
            totals[own, 0] += health
            counts[own, 0] += 1.0
        elif unit["kind"] == Kind.TOWER:
            totals[own, 1] += health
            counts[own, 1] += 1.0
        elif unit["kind"] == Kind.HERO:
            totals[own, 2] += health
            counts[own, 2] += 1.0
            totals[own, 3] -= unit["deaths"]
            totals[own, 4] += unit["level"]
            counts[own, 4] += 1.0
            counts[own, 3] = 1.0  # deaths are counted, not averaged
    for hint in range(len(WEIGHTS)):
        ahead = totals[1, hint] / counts[1, hint] - totals[0, hint] / counts[0, hint]
        out[hint] = WEIGHTS[hint] * ahead


@njit
def reward(
    before: Parts, after: Parts, outcome: int, team: int, discount: float, out: Parts
) -> None:
    """The parts of one decision's reward, from the standing before and after it."""
    over = outcome != Outcome.ONGOING
    out[0] = 0.0
    if outcome in (Outcome.BLUE_WIN, Outcome.RED_WIN):
        won = (outcome == Outcome.BLUE_WIN) == (team == Team.BLUE)
        out[0] = 1.0 if won else -1.0
    for hint in range(len(WEIGHTS)):
        out[1 + hint] = (0.0 if over else discount * after[hint]) - before[hint]
