"""Whom towers and bases shoot, and how they defend their heroes."""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.combat import can_attack, is_building
from simulation.contracts import NEUTRAL, EventKind, Kind, Records
from simulation.events import Log


@njit(cache=True)
def towers_choose(entities: Records) -> None:
    """Stay on the current target while it is in reach. Otherwise the nearest minion, then hero."""
    for slot in range(len(entities)):
        tower = entities[slot]
        if not is_building(tower):
            continue
        if tower["target"] >= 0 and can_attack(entities, slot, tower["target"]):
            continue
        tower["target"], best_is_minion, nearest = -1, False, np.inf
        for other in range(len(entities)):
            if not can_attack(entities, slot, other):
                continue
            unit = entities[other]
            if unit["team"] == NEUTRAL:
                continue
            is_minion = unit["kind"] == Kind.MINION
            squared = (unit["x"] - tower["x"]) ** 2 + (unit["y"] - tower["y"]) ** 2
            if (is_minion and not best_is_minion) or (
                is_minion == best_is_minion and squared < nearest
            ):
                tower["target"], best_is_minion, nearest = other, is_minion, squared


@njit(cache=True)
def towers_defend(entities: Records, log: Log) -> None:
    """A hero who hurt an enemy hero this tick becomes the target of that hero's towers."""
    events: Records = log[0]
    used: npt.NDArray[np.int64] = log[1]
    for event in events[: used[0]]:
        if event["kind"] != EventKind.DAMAGE:
            continue
        culprit, victim = entities[event["source"]], entities[event["target"]]
        if culprit["kind"] != Kind.HERO or victim["kind"] != Kind.HERO:
            continue
        for slot in range(len(entities)):
            tower = entities[slot]
            if (
                is_building(tower)
                and can_attack(entities, slot, event["source"])
                and (tower["target"] < 0 or entities[tower["target"]]["kind"] != Kind.HERO)
            ):
                tower["target"] = event["source"]
