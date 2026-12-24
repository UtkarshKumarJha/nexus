"""Who can hit whom, and what happens when they do.

Hits are collected first and settled together at the end of the tick, so the order in which units
are processed never decides a fight.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import EventKind, Kind, Records

# (events, how many are used), and (damage per slot, first unit to hit each slot or -1).
type Log = tuple[Records, npt.NDArray[np.int64]]
type Hits = tuple[npt.NDArray[np.float64], npt.NDArray[np.int64]]


@njit
def emit(log: Log, kind: int, source: int, target: int, amount: float) -> None:
    events, used = log
    if used[0] == len(events):
        raise RuntimeError("the event buffer is full")
    event = events[used[0]]
    event["kind"], event["source"], event["target"], event["amount"] = kind, source, target, amount
    used[0] += 1


@njit
def gap(a: np.void, b: np.void) -> float:
    """Distance between the edges of two bodies. Negative when they overlap."""
    return math.sqrt((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) - a["radius"] - b["radius"]


@njit
def is_protected(entities: Records, unit: np.void) -> bool:
    """A base cannot be hurt before one of its team's towers has fallen."""
    if unit["kind"] != Kind.BASE:
        return False
    for other in entities:
        if other["kind"] == Kind.TOWER and other["team"] == unit["team"] and other["hp"] <= 0.0:
            return False
    return True


@njit
def can_attack(entities: Records, source: int, target: int) -> bool:
    attacker, victim = entities[source], entities[target]
    return (
        attacker["hp"] > 0.0
        and victim["hp"] > 0.0
        and attacker["team"] != victim["team"]
        and gap(attacker, victim) <= attacker["attack_range"]
        and not is_protected(entities, victim)
    )


@njit
def hit(hits: Hits, log: Log, source: int, target: int, amount: float) -> None:
    damage, first = hits
    damage[target] += amount
    if first[target] < 0:
        first[target] = source
    emit(log, EventKind.DAMAGE, source, target, amount)


@njit
def attack(entities: Records, hits: Hits, log: Log, source: int, target: int, tick: int) -> bool:
    """Basic attack, if it is ready and the target is in reach."""
    attacker = entities[source]
    if tick < attacker["attack_ready"] or not can_attack(entities, source, target):
        return False
    attacker["attack_ready"] = tick + attacker["attack_period"]
    hit(hits, log, source, target, attacker["attack_damage"])
    return True


@njit
def settle(entities: Records, hits: Hits, log: Log, rules: np.void, tick: int) -> None:
    """Apply everything that landed this tick at once."""
    damage, first = hits
    for slot in range(len(entities)):
        unit = entities[slot]
        if unit["hp"] <= 0.0 or damage[slot] == 0.0:
            continue
        unit["hp"] = max(unit["hp"] - damage[slot], 0.0)
        if unit["hp"] == 0.0:
            emit(log, EventKind.DEATH, first[slot], slot, 0.0)
            if unit["kind"] == Kind.HERO:
                extra = (unit["level"] - 1) * rules["respawn_per_level"]
                unit["respawn_at"] = tick + rules["respawn_time"] + extra
                unit["deaths"] += 1
                if entities[first[slot]]["kind"] == Kind.HERO:
                    entities[first[slot]]["kills"] += 1
