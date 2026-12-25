"""What each hero is good at all the time, without mana or cooldown. Only with `passives` on.

| Hero | Passive |
|---|---|
| Kestrel | Keen Eye: basic attacks hurt weakened targets more |
| Bastion | Old Stone: takes less damage while badly hurt |
| Willow | Grove's Breath: heroes of the own team near it recover, itself included |
"""

import math

import numpy as np
from numba import njit

from simulation.contracts import Hero, Kind, Records


@njit(cache=True)
def is_hero(unit: np.void, hero: int, rules: np.void) -> bool:
    """Whether this unit is that hero and passives count."""
    return bool(rules["passives"] and unit["kind"] == Kind.HERO and unit["hero"] == hero)


@njit(cache=True)
def keen_eye(attacker: np.void, target: np.void, rules: np.void) -> float:
    """By how much a basic attack is multiplied."""
    weak = target["hp"] < rules["keen_eye_below"] * target["max_hp"]
    if weak and is_hero(attacker, Hero.KESTREL, rules):
        return 1.0 + float(rules["keen_eye_bonus"])
    return 1.0


@njit(cache=True)
def old_stone(unit: np.void, rules: np.void) -> float:
    """By how much damage taken is multiplied."""
    hurt = unit["hp"] < rules["old_stone_below"] * unit["max_hp"]
    if hurt and is_hero(unit, Hero.BASTION, rules):
        return 1.0 - float(rules["old_stone_cut"])
    return 1.0


@njit(cache=True)
def groves_breath(entities: Records, slot: int, rules: np.void) -> float:
    """The share of its hp that a hero recovers per second. Two Willows are no better than one."""
    me = entities[slot]
    for other in entities:
        if (
            is_hero(other, Hero.WILLOW, rules)
            and other["team"] == me["team"]
            and other["hp"] > 0.0
            and math.sqrt((other["x"] - me["x"]) ** 2 + (other["y"] - me["y"]) ** 2)
            <= rules["breath_radius"]
        ):
            return float(rules["breath_rate"])
    return 0.0
