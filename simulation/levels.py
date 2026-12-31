"""Experience from nearby enemy deaths, and the levels it buys."""

import numpy as np
from numba import njit

from simulation.combat import gap
from simulation.contracts import NEUTRAL, EventKind, Kind, Records
from simulation.events import Log, emit


@njit(cache=True)
def experience_for(level: int, step: float) -> float:
    """Experience needed in total to reach a level. Each level costs one `step` more."""
    return step * level * (level - 1) / 2


@njit(cache=True)
def progress(hero: np.void, step: float) -> float:
    """The share of the way from this level to the next one."""
    reached = experience_for(hero["level"], step)
    needed = experience_for(hero["level"] + 1, step) - reached
    return float(min((hero["experience"] - reached) / needed, 1.0))


@njit(cache=True)
def share_experience(entities: Records, log: Log, rules: np.void) -> None:
    """Living heroes near an enemy's death share its bounty, whoever landed the last hit."""
    events, used = log
    for i in range(used[0]):  # level-ups added below are not deaths
        if events[i]["kind"] != EventKind.DEATH:
            continue
        fallen, sharers, source = entities[events[i]["target"]], 0, events[i]["source"]
        if fallen["team"] == NEUTRAL and source < 0:
            continue  # both teams defeated it at once
        winners = entities[source]["team"] if fallen["team"] == NEUTRAL else 1 - fallen["team"]
        for hero in entities:
            sharers += earns(hero, winners, fallen, rules)
        for slot in range(len(entities)):
            if earns(entities[slot], winners, fallen, rules):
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


@njit(cache=True)
def earns(hero: np.void, winners: int, fallen: np.void, rules: np.void) -> bool:
    return bool(
        hero["kind"] == Kind.HERO
        and hero["hp"] > 0.0
        and hero["team"] == winners
        and gap(hero, fallen) <= rules["experience_range"]
    )
