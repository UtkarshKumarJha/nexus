"""Walking, dashing, and bodies that cannot share a place.

Everyone walks first. Overlaps are then worked out for all units from the same positions and
corrected together, so nobody gains from being processed first.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.config import DT
from simulation.contracts import Kind, Records, Team


@njit
def side(unit: np.void) -> float:
    """The sign of x on this unit's half of the map."""
    return 1.0 if unit["team"] == Team.RED else -1.0


@njit
def resolve(
    entities: Records,
    before_x: npt.NDArray[np.float64],
    before_y: npt.NDArray[np.float64],
    rules: np.void,
    tick: int,
) -> None:
    """After everyone has walked: undo overlaps, stay on the map, and note the real speed."""
    push_x, push_y = pushes(entities, tick)
    for slot in range(len(entities)):
        unit = entities[slot]
        if unit["hp"] > 0.0 and unit["move_speed"] > 0.0:
            unit["x"] += push_x[slot]
            unit["y"] += push_y[slot]
            keep_out_of_buildings(entities, unit)
            limit_x = rules["half_length"] - unit["radius"]
            limit_y = rules["half_width"] - unit["radius"]
            unit["x"] = min(max(unit["x"], -limit_x), limit_x)
            unit["y"] = min(max(unit["y"], -limit_y), limit_y)
        unit["vx"] = (unit["x"] - before_x[slot]) / DT
        unit["vy"] = (unit["y"] - before_y[slot]) / DT


@njit
def heroes_walk(entities: Records, commands: Records, tick: int) -> None:
    for slot in range(len(commands)):
        hero, command = entities[slot], commands[slot]
        if hero["hp"] <= 0.0:
            continue
        if tick < hero["dash_until"]:
            hero["x"] += hero["dash_x"]
            hero["y"] += hero["dash_y"]
        elif tick >= hero["locked_until"]:
            length = math.sqrt(command["move_x"] ** 2 + command["move_y"] ** 2)
            distance = hero["move_speed"] * DT / max(length, 1.0)
            hero["x"] += command["move_x"] * distance
            hero["y"] += command["move_y"] * distance


@njit
def pushes(entities: Records, tick: int) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """How far each walking unit has to give way. Both units of a pair give way by half.

    Dashing units pass through others. Pushes by a unit's own team and by the enemy are summed
    apart: floating-point sums depend on order, and this keeps the two sides exact mirrors.
    """
    n = len(entities)
    push = np.zeros((n, 2, 2))  # unit, by enemies or by allies, x and y
    for i in range(n):
        a = entities[i]
        if a["hp"] <= 0.0 or a["move_speed"] == 0.0 or tick < a["dash_until"]:
            continue
        for j in range(i + 1, n):
            b = entities[j]
            if b["hp"] <= 0.0 or b["move_speed"] == 0.0 or tick < b["dash_until"]:
                continue
            dx, dy = a["x"] - b["x"], a["y"] - b["y"]
            reach = a["radius"] + b["radius"]
            squared = dx * dx + dy * dy
            if squared >= reach * reach:
                continue
            distance, allies = math.sqrt(squared), int(a["team"] == b["team"])
            if distance > 0.0:
                give = 0.5 * (reach - distance) / distance
                dx, dy = dx * give, dy * give
            elif allies:
                dx, dy = 0.0, 0.5 * reach * side(a)
            else:
                dx, dy = 0.5 * reach * side(a), 0.0
            push[i, allies, 0] += dx
            push[i, allies, 1] += dy
            push[j, allies, 0] -= dx
            push[j, allies, 1] -= dy
    return push[:, 0, 0] + push[:, 1, 0], push[:, 0, 1] + push[:, 1, 1]


@njit
def keep_out_of_buildings(entities: Records, unit: np.void) -> None:
    for building in entities:
        if building["kind"] not in (Kind.TOWER, Kind.BASE) or building["hp"] <= 0.0:
            continue
        dx, dy = unit["x"] - building["x"], unit["y"] - building["y"]
        reach = unit["radius"] + building["radius"]
        distance = math.sqrt(dx * dx + dy * dy)
        if distance >= reach:
            continue
        if distance > 0.0:
            unit["x"] = building["x"] + dx / distance * reach
            unit["y"] = building["y"] + dy / distance * reach
        else:
            unit["x"] = building["x"] + side(unit) * reach
