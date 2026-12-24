"""What each hero did in a match. Measured to find bad habits, never rewarded."""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import NEUTRAL, Action, EventKind, Kind, Records
from simulation.movement import side

STATS = (
    "hero_damage",
    "minion_damage",
    "building_damage",
    "creature_damage",
    "lances",
    "lances_that_hit_the_hero",
    "slipsteps",
    "kills",
    "kills_after_the_tower_fell",
    "deaths",
    "idle_ticks",  # alive, ordered neither to walk nor to act
    "fountain_ticks",  # alive, within reach of the own fountain
    "ticks",
    "level",  # at the end
)
(
    HERO,
    MINION,
    BUILDING,
    CREATURE,
    LANCES,
    HITS,
    SLIPSTEPS,
    KILLS,
    LATE_KILLS,
    DEATHS,
    IDLE,
    FOUNTAIN,
    TICKS,
    LEVEL,
) = range(len(STATS))


@njit
def record(
    entities: Records,
    commands: Records,
    events: Records,
    used: int,
    rules: np.void,
    stats: npt.NDArray[np.float64],
) -> None:
    """Add one tick to the stats of every seat, shape (seat, len(STATS))."""
    seats = len(stats)
    for event in events[:used]:
        source, target = event["source"], event["target"]
        if event["kind"] == EventKind.CAST:
            stats[source, LANCES if int(event["amount"]) == Action.ABILITY_1 else SLIPSTEPS] += 1.0
        elif event["kind"] == EventKind.DAMAGE and source < seats:
            kind = entities[target]["kind"]
            column = HERO if kind == Kind.HERO else MINION if kind == Kind.MINION else BUILDING
            if entities[target]["team"] == NEUTRAL:
                column = CREATURE
            stats[source, column] += event["amount"]
            if kind == Kind.HERO and event["amount"] >= rules["lance_damage"]:
                stats[source, HITS] += 1.0
        elif event["kind"] == EventKind.DEATH and target < seats:
            stats[target, DEATHS] += 1.0
            if source < seats:
                stats[source, KILLS] += 1.0
                stats[source, LATE_KILLS] += 1.0 if lost_a_tower(entities, target) else 0.0
    for seat in range(seats):
        hero, command = entities[seat], commands[seat]
        stats[seat, TICKS] += 1.0
        stats[seat, LEVEL] = hero["level"]
        if hero["hp"] <= 0.0:
            continue
        still = command["move_x"] == 0.0 and command["move_y"] == 0.0
        if still and command["action"] == Action.NONE:
            stats[seat, IDLE] += 1.0
        home_x = rules["hero_spawn_x"] * side(hero)
        if math.hypot(hero["x"] - home_x, hero["y"]) <= rules["fountain_radius"]:
            stats[seat, FOUNTAIN] += 1.0


@njit
def lost_a_tower(entities: Records, hero: int) -> bool:
    for unit in entities:
        if unit["kind"] == Kind.TOWER and unit["team"] == entities[hero]["team"]:
            if unit["hp"] <= 0.0:
                return True
    return False
