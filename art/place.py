"""Which map is painted, and where its parts are: --map duel (1v1) or --map threes (three lanes).

Both have the same base and the same country around them. The larger one has more field between: it
is LONGER and WIDER by some units on each side. Here y points away from the camera, so it is minus
the y of the simulation.
"""

import json
import math
import sys
from itertools import pairwise
from pathlib import Path

import numpy as np
from forge import PITCH, Array

NAME = sys.argv[sys.argv.index("--map") + 1] if "--map" in sys.argv else "duel"
LARGE = NAME == "threes"
MAP = json.loads((Path(__file__).parent / f"{NAME}.json").read_text())
FIELD = np.array([MAP["half_length"], MAP["half_width"]])
LONGER, WIDER = FIELD - [33.0, 8.0]
PICTURE = (0.0, 4.0, 120.0, 88.0) if LARGE else (0.0, 3.0, 84.0, 64.0)  # its middle and size
TILES = (8, 6) if LARGE else (6, 4)  # it is rendered in so many pieces
BEYOND = 26.0 if LARGE else 0.0  # how much further the country reaches
MORE = (1 + BEYOND / 78) ** 2  # and how much more grows there

LANES = [np.array(lane) * [1, -1] for lane in MAP["lanes"]]
BRIDGES = [float(lane[1, 1]) for lane in LANES]  # y of each
SPRING, NEXUS = MAP["fountain_x"], 25.0 + LONGER
TOWERS = [(20.0, y) for y in BRIDGES] if LARGE else [(15.0, 0.0)]  # on the side of red
SQUARE = 28.4 + LONGER, 7.3  # middle and radius of the paved square at each end
CASTLE = 26.5 + LONGER, 13.4 + WIDER  # its gate
CAMPS = [(x, y) for x in (-11.0, 11.0) for y in (-7.0, 7.0)] if LARGE else []
FALL_FAR, FALL_NEAR = 15.5 + WIDER, -10.8 - WIDER  # where the river falls over a cliff
ENTRY = (SPRING - 2.6, 7.9) if LARGE else (19.6, 4.6)  # fires beside the way into the square
FIRES = [(CASTLE[0] + u, CASTLE[1] - 2.2) for u in (-2.0125, 2.0125)]
FIRES += [(ENTRY[0], y) for y in (ENTRY[1], -ENTRY[1])]  # all on the side of red


def river_x(y: Array) -> Array:
    bends = np.array(MAP["river"]["x"])
    return np.interp(-np.asarray(y), np.arange(len(bends)) - len(bends) // 2, bends)


WARDENS = [(float(river_x(y)), y) for y in (-7.0, 7.0)] if LARGE else []


def without(x: Array, middle: float) -> Array:
    """Leaves out so much on each side of the middle: a larger map seen as if it were the small."""
    return x - np.clip(x, -middle, middle)


def on_lane(x: Array, y: Array, lane: Array) -> tuple[Array, Array]:
    """How far along a lane, from its middle, and how far to the side of it."""
    along, aside, best = (np.zeros(np.shape(x)), np.zeros(np.shape(x)), np.full(np.shape(x), 1e9))
    steps = np.hypot(*np.diff(lane, axis=0).T)
    begun = np.concatenate([[0], np.cumsum(steps)]) - steps.sum() / 2
    for i, (a, b) in enumerate(pairwise(lane)):
        way = (b - a) / steps[i]
        t = (x - a[0]) * way[0] + (y - a[1]) * way[1]
        low = -99.0 if i == 0 else 0.0
        t = np.clip(t, low, 99.0 if i == len(steps) - 1 else steps[i])
        off = np.hypot(x - a[0] - t * way[0], y - a[1] - t * way[1])
        side = np.sign((y - a[1]) * way[0] - (x - a[0]) * way[1])
        near = off < best - 1e-9
        best = np.where(near, off, best)
        along, aside = np.where(near, begun[i] + t, along), np.where(near, off * side, aside)
    return along, aside


def from_lanes(x: Array, y: Array) -> Array:
    """Distance to the middle of the nearest lane."""
    return np.min([np.abs(on_lane(x, y, lane)[1]) for lane in LANES], axis=0)


def from_paths(x: Array, y: Array) -> Array:
    """Distance to the paths from the lanes to the camps, and on to the river."""
    near = np.full(np.shape(x), 99.0)
    bend = 0.55 * np.sin(np.asarray(x) * 0.9) + 0.4 * np.sin(np.asarray(y) * 1.1)
    for cx, cy in CAMPS:
        near = np.minimum(near, np.hypot(x - cx - bend, np.maximum(np.abs(y - cy) - 7, 0)))
        low, high = sorted((math.copysign(3.0, cx), cx))
        near = np.minimum(
            near, np.hypot(y - cy - bend, np.maximum(np.maximum(low - x, x - high), 0))
        )
    return near


def from_spots(x: Array, y: Array, spots: list[tuple[float, float]]) -> Array:
    return np.min(
        [np.hypot(x - a, y - b) for a, b in spots] or [np.full(np.shape(x), 99.0)], axis=0
    )


def in_picture(x: float, y: float) -> tuple[float, float]:
    """Where a spot on the ground is in the picture plane."""
    return (x - y) / math.sqrt(2), (x + y) / math.sqrt(2) * math.sin(PITCH)


def ruins() -> list[tuple[float, float, float, float]]:
    """What changes in the picture when a building falls: towers of blue and red, then nexuses."""
    towers = [(s * x, y) for x, y in TOWERS for s in (-1, 1)]
    return [
        (a + 0.2, b + 1.5, *size)
        for spots, size in ((towers, (6.6, 8.4)), ([(-NEXUS, 0), (NEXUS, 0)], (9.2, 9.8)))
        for a, b in (in_picture(*spot) for spot in spots)
    ]


def buildings() -> list[tuple[float, float]]:
    """In the same order, where they stand."""
    return [(s * x, y) for x, y in [*TOWERS, (NEXUS, 0.0)] for s in (-1, 1)]
