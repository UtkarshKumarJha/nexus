"""Where the lanes run. One lane is straight; with three, the outer two bend back to the bases."""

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
