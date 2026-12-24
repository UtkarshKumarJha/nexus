"""Experience from nearby enemy deaths, and the levels it buys."""

import numpy as np
from numba import njit

from simulation.combat import Log, emit, gap
from simulation.contracts import EventKind, Kind, Records


@njit
def experience_for(level: int, step: float) -> float:
    """Experience needed in total to reach a level. Each level costs one `step` more."""
    return step * level * (level - 1) / 2


@njit
def share_experience(entities: Records, log: Log, rules: np.void) -> None:
    """Living heroes near an enemy's death share its bounty, whoever landed the last hit."""
    events, used = log
    for i in range(used[0]):  # level-ups added below are not deaths
        if events[i]["kind"] != EventKind.DEATH:
            continue
        fallen, sharers = entities[events[i]["target"]], 0
        for hero in entities:
            sharers += earns(hero, fallen, rules)
        for slot in range(len(entities)):
            if earns(entities[slot], fallen, rules):
                entities[slot]["experience"] += fallen["bounty"] / sharers
    for slot in range(len(entities)):
        hero = entities[slot]
        while (
            hero["kind"] == Kind.HERO
            and hero["level"] < rules["max_level"]
            and hero["experience"] >= experience_for(hero["level"] + 1, rules["level_experience"])
        ):
            hero["level"] += 1
            hero["max_hp"] += rules["hp_per_level"]
            hero["hp"] += rules["hp_per_level"]
            hero["attack_damage"] += rules["damage_per_level"]
            emit(log, EventKind.LEVEL_UP, -1, slot, float(hero["level"]))


@njit
def earns(hero: np.void, fallen: np.void, rules: np.void) -> bool:
    return bool(
        hero["kind"] == Kind.HERO
        and hero["hp"] > 0.0
        and hero["team"] != fallen["team"]
        and gap(hero, fallen) <= rules["experience_range"]
    )
