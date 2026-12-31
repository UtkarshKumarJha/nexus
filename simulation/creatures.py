"""The jungle: creatures that belong to nobody, fight back when hurt, and return after a while."""

import math

import numpy as np
from numba import njit

from simulation.combat import gap
from simulation.config import DT
from simulation.contracts import EventKind, Kind, Records
from simulation.events import Log

RECOVERY = 0.2  # share of maximum hp per second while nobody fights it


@njit(cache=True)
def is_creature(unit: np.void) -> bool:
    return bool(unit["kind"] == Kind.CAMP or unit["kind"] == Kind.WARDEN)


@njit(cache=True)
def creatures_rest(entities: Records, rules: np.void, tick: int) -> None:
    """Return after death, give up a chase that leads too far, and recover when left alone."""
    for unit in entities:
        if not is_creature(unit):
            continue
        if unit["hp"] <= 0.0:
            if tick >= unit["respawn_at"]:
                unit["hp"], unit["target"] = unit["max_hp"], -1
                unit["x"], unit["y"] = unit["home_x"], unit["home_y"]
            continue
        away = math.sqrt((unit["x"] - unit["home_x"]) ** 2 + (unit["y"] - unit["home_y"]) ** 2)
        if unit["target"] >= 0 and (entities[unit["target"]]["hp"] <= 0.0 or away > rules["leash"]):
            unit["target"] = -1
        if unit["target"] < 0:
            unit["hp"] = min(unit["hp"] + RECOVERY * unit["max_hp"] * DT, unit["max_hp"])


@njit(cache=True)
def creatures_fight_back(entities: Records, log: Log, rules: np.void, tick: int) -> None:
    """Go for the nearest hero who hurt it this tick. A defeated Warden strengthens the winners."""
    events, used = log
    for event in events[: used[0]]:
        if event["target"] < 0 or not is_creature(entities[event["target"]]):
            continue
        creature, source = entities[event["target"]], event["source"]
        if event["kind"] == EventKind.DAMAGE and creature["hp"] > 0.0:
            old = creature["target"]
            if old < 0 or gap(creature, entities[source]) < gap(creature, entities[old]):
                creature["target"] = source
        elif event["kind"] == EventKind.DEATH:
            is_warden = creature["kind"] == Kind.WARDEN
            wait = rules["warden_respawn"] if is_warden else rules["camp_respawn"]
            creature["respawn_at"], creature["target"] = tick + wait, -1
            if is_warden and source >= 0:
                for hero in entities:
                    if hero["kind"] == Kind.HERO and hero["team"] == entities[source]["team"]:
                        hero["strong_until"] = tick + 1 + rules["blessing_time"]
