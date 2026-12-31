"""Who can hit whom, and what happens when they do.

Hits are collected first and settled together at the end of the tick, so the order in which units
are processed never decides a fight.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import NEUTRAL, Action, EventKind, Item, Kind, Records, Team
from simulation.events import Log, emit
from simulation.fractures import strike_fracture
from simulation.items import owns
from simulation.passives import keen_eye, old_stone

# What happened to each slot this tick: damage and the first unit that hit it or -1, both by team,
# and ticks of stun and of root.
type Hits = tuple[
    npt.NDArray[np.float64], npt.NDArray[np.int64], npt.NDArray[np.int64], npt.NDArray[np.int64]
]


@njit(cache=True)
def gap(a: np.void, b: np.void) -> float:
    """Distance between the edges of two bodies. Negative when they overlap."""
    return math.sqrt((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) - a["radius"] - b["radius"]


@njit(cache=True)
def is_building(unit: np.void) -> bool:
    """Towers and bases. Both shoot."""
    return bool(unit["kind"] == Kind.TOWER or unit["kind"] == Kind.BASE)


@njit(cache=True)
def is_protected(entities: Records, unit: np.void) -> bool:
    """A base cannot be hurt before one of its team's towers has fallen."""
    if unit["kind"] != Kind.BASE:
        return False
    for other in entities:
        if other["kind"] == Kind.TOWER and other["team"] == unit["team"] and other["hp"] <= 0.0:
            return False
    return True


@njit(cache=True)
def can_attack(entities: Records, source: int, target: int) -> bool:
    attacker, victim = entities[source], entities[target]
    return (
        attacker["hp"] > 0.0
        and victim["hp"] > 0.0
        and attacker["team"] != victim["team"]
        and gap(attacker, victim) <= attacker["attack_range"]
        and not is_protected(entities, victim)
    )


@njit(cache=True)
def hit(
    entities: Records,
    hits: Hits,
    log: Log,
    rules: np.void,
    tick: int,
    source: int,
    target: int,
    amount: float,
    action: int,
) -> None:
    if tick < entities[source]["strong_until"]:
        amount *= 1.0 + rules["blessing"]
    damage, first, _, _ = hits
    team = entities[source]["team"]
    damage[target, team] += amount
    if first[target, team] < 0:
        first[target, team] = source
    emit(log, EventKind.DAMAGE, source, target, amount, action)


@njit(cache=True)
def attack(
    entities: Records, hits: Hits, log: Log, rules: np.void, tick: int, source: int, target: int
) -> bool:
    """Basic attack, if it is ready and the target is in reach."""
    attacker = entities[source]
    if tick < attacker["attack_ready"] or not can_attack(entities, source, target):
        return False
    attacker["attack_ready"] = tick + attacker["attack_period"]
    victim = entities[target]
    amount = attacker["attack_damage"] * keen_eye(attacker, victim, rules)
    if is_building(victim) and owns(attacker, Item.BREAKER):
        amount *= 1.0 + rules["breaker_bonus"]
    amount += strike_fracture(entities, log, rules, tick, source, target)
    hit(entities, hits, log, rules, tick, source, target, amount, Action.ATTACK)
    return True


@njit(cache=True)
def siege(rules: np.void, tick: int) -> float:
    """By how much damage to towers and bases is multiplied. It grows late in a match, so that a
    match ends with a fallen base and not with the clock."""
    waves = (tick - rules["siege_from"]) // rules["wave_interval"] + 1
    return 1.0 + float(rules["siege_growth"]) * max(waves, 0)


@njit(cache=True)
def settle(entities: Records, hits: Hits, log: Log, rules: np.void, tick: int) -> None:
    """Apply everything that landed this tick at once."""
    damage, first, stun, root = hits
    for slot in range(len(entities)):
        unit = entities[slot]
        total = damage[slot, Team.BLUE] + damage[slot, Team.RED] + damage[slot, NEUTRAL]
        if unit["hp"] <= 0.0 or total == 0.0:
            continue
        unit["recall_at"] = 0
        if stun[slot] > 0:
            unit["stunned_until"] = max(unit["stunned_until"], tick + 1 + stun[slot])
        if root[slot] > 0:
            unit["rooted_until"] = max(unit["rooted_until"], tick + 1 + root[slot])
        total *= old_stone(unit, rules)
        if owns(unit, Item.PLATE):
            total *= 1.0 - rules["plate_cut"]
        if is_building(unit):
            total *= siege(rules, tick)
        if tick < unit["shield_until"]:
            absorbed = min(unit["shield"], total)
            unit["shield"] -= absorbed
            total -= absorbed
        unit["hp"] = max(unit["hp"] - total, 0.0)
        if unit["hp"] == 0.0:
            killer = who_killed(damage[slot], first[slot])
            emit(log, EventKind.DEATH, killer, slot, 0.0)
            if unit["kind"] == Kind.HERO:
                extra = (unit["level"] - 1) * rules["respawn_per_level"]
                unit["respawn_at"] = tick + rules["respawn_time"] + extra
                unit["deaths"] += 1
                if entities[killer]["kind"] == Kind.HERO:
                    entities[killer]["kills"] += 1


@njit(cache=True)
def drink(entities: Records, log: Log, rules: np.void) -> None:
    """Bloodroot heals its hero by a share of the damage it did this tick, except to buildings."""
    events, used = log
    for event in events[: used[0]]:
        if event["kind"] != EventKind.DAMAGE:
            continue
        source, target = entities[event["source"]], entities[event["target"]]
        if source["hp"] > 0.0 and owns(source, Item.BLOODROOT) and not is_building(target):
            healed = source["hp"] + rules["bloodroot_drink"] * event["amount"]
            source["hp"] = min(healed, source["max_hp"])


@njit(cache=True)
def who_killed(damage: npt.NDArray[np.float64], first: npt.NDArray[np.int64]) -> int:
    """The first to hit, from the team that did more damage this tick, or -1 for a tie.

    Only a creature can be hit by both teams at once. A tie must not go to the lower slot, which
    would always be blue.
    """
    blue, red = damage[Team.BLUE], damage[Team.RED]
    if blue == red:
        return int(first[NEUTRAL])  # -1, unless a creature did it
    return int(first[Team.BLUE] if blue > red else first[Team.RED])
