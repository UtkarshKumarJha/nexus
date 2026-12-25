"""Where the lanes and the river run.

One lane is straight; with three, the outer two bend back to the bases. The river crosses the map
through its middle, and the lanes cross the river.
"""

import numpy as np
from numba import njit

BEND = 3.0  # behind its tower, a side lane starts to bend towards the base


@njit(cache=True)
def lane_y(centre: float, x: float, rules: np.void) -> float:
    """The middle of a lane at some x, for the lane whose middle section lies at y = centre."""
    bend_x = rules["tower_x"] + BEND
    share = (rules["base_x"] - abs(x)) / (rules["base_x"] - bend_x)
    return float(centre * min(max(share, 0.0), 1.0))


@njit(cache=True)
def lane_centre(number: int, home: float, rules: np.void) -> float:
    """Lanes as a team counts them: the middle, then its left and its right. `home` is its side."""
    if rules["lanes"] == 1 or number % 3 == 0:
        return 0.0
    return float((rules["lane_gap"] if number % 3 == 1 else -rules["lane_gap"]) * home)


@njit(cache=True)
def nearest_lane(y: float, rules: np.void) -> float:
    """The middle of the lane that is nearest to some y, where the lanes cross the river."""
    if rules["lanes"] == 1:
        return 0.0
    return float(rules["lane_gap"] * min(max(round(y / rules["lane_gap"]), -1), 1))


@njit(cache=True)
def river_x(y: float) -> float:
    """The middle of the river at some y. It winds, and river_x(-y) is exactly -river_x(y)."""
    return -0.9 * _swing(y / 9.5) - 0.8 * _swing(y / 26.0)


@njit(cache=True)
def _swing(turn: float) -> float:
    """Like sin(pi * turn), but from plain arithmetic: a sine can differ between computers."""
    part = abs(turn) % 2.0
    height = 4.0 * part * (1.0 - part) if part < 1.0 else 4.0 * (part - 1.0) * (part - 2.0)
    return height if turn >= 0.0 else -height
