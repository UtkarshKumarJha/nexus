"""Kestrel's two abilities: Lance, a projectile, and Slipstep, a dash."""

import math

import numpy as np
from numba import njit

from simulation.combat import Hits, Log, emit, hit
from simulation.config import DT
from simulation.contracts import Action, EventKind, Kind, Records


@njit
def cast(
    entities: Records,
    projectiles: Records,
    log: Log,
    rules: np.void,
    tick: int,
    slot: int,
    command: np.void,
) -> None:
    """Use an ability in the aimed direction, if it is ready, paid for and aimed at all."""
    hero = entities[slot]
    aim = math.sqrt(command["aim_x"] ** 2 + command["aim_y"] ** 2)
    if hero["hp"] <= 0.0 or aim == 0.0:
        return
    x, y = command["aim_x"] / aim, command["aim_y"] / aim
    if command["action"] == Action.ABILITY_1:
        if tick < hero["ability_1_ready"] or hero["mana"] < rules["lance_mana"]:
            return
        hero["mana"] -= rules["lance_mana"]
        hero["ability_1_ready"] = tick + rules["lance_cooldown"]
        hero["locked_until"] = tick + 1 + rules["attack_lock"]
        lance = projectiles[slot]
        lance["x"], lance["y"] = hero["x"], hero["y"]
        lance["aim_x"], lance["aim_y"], lance["left"] = x, y, rules["lance_range"]
    else:
        if tick < hero["ability_2_ready"] or hero["mana"] < rules["slipstep_mana"]:
            return
        hero["mana"] -= rules["slipstep_mana"]
        hero["ability_2_ready"] = tick + rules["slipstep_cooldown"]
        hero["dash_until"] = tick + 1 + rules["slipstep_time"]
        step = rules["slipstep_distance"] / rules["slipstep_time"]
        hero["dash_x"], hero["dash_y"] = x * step, y * step
    emit(log, EventKind.CAST, slot, -1, float(command["action"]))


@njit
def fly(
    entities: Records, projectiles: Records, hits: Hits, log: Log, rules: np.void, tick: int
) -> None:
    """Move every Lance and stop it at the first enemy on its path. Buildings do not stop it."""
    for owner in range(len(projectiles)):
        lance = projectiles[owner]
        if lance["left"] <= 0.0:
            continue
        step = min(rules["lance_speed"] * DT, lance["left"])
        struck, nearest = -1, step
        for slot in range(len(entities)):
            unit = entities[slot]
            if (
                unit["hp"] <= 0.0
                or unit["team"] == entities[owner]["team"]
                or unit["kind"] in (Kind.TOWER, Kind.BASE)
            ):
                continue
            to_x, to_y = unit["x"] - lance["x"], unit["y"] - lance["y"]
            along = min(max(to_x * lance["aim_x"] + to_y * lance["aim_y"], 0.0), step)
            miss_x, miss_y = to_x - along * lance["aim_x"], to_y - along * lance["aim_y"]
            touch = unit["radius"] + rules["lance_radius"]
            if miss_x**2 + miss_y**2 <= touch**2 and (struck < 0 or along < nearest):
                struck, nearest = slot, along
        lance["x"] += lance["aim_x"] * nearest
        lance["y"] += lance["aim_y"] * nearest
        lance["left"] -= step
        if struck >= 0:
            lance["left"] = 0.0
            extra = (entities[owner]["level"] - 1) * rules["lance_per_level"]
            amount = rules["lance_damage"] + extra
            hit(entities, hits, log, rules, tick, owner, struck, amount)
