"""Walking, dashing, and bodies that cannot share a place.

Everyone walks first. Overlaps are then worked out for all units from the same positions and
corrected together, so nobody gains from being processed first.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.config import DT
from simulation.contracts import NEUTRAL, Action, Kind, Records, Team
from simulation.lanes import nearest_lane, river_x


@njit(cache=True)
def side(unit: np.void) -> float:
    """The sign of x on this unit's half of the map."""
    return 1.0 if unit["team"] == Team.RED else -1.0


@njit(cache=True)
def at_home(hero: np.void, rules: np.void) -> bool:
    """In the fountain, where its team heals."""
    away = math.sqrt((hero["x"] - rules["hero_spawn_x"] * side(hero)) ** 2 + hero["y"] ** 2)
    return bool(away <= rules["fountain_radius"])


@njit(cache=True)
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
            if unit["kind"] == Kind.HERO:
                keep_out_of_river(unit, before_x[slot], before_y[slot], rules, tick)
        unit["vx"] = (unit["x"] - before_x[slot]) / DT
        unit["vy"] = (unit["y"] - before_y[slot]) / DT


@njit(cache=True)
def held(unit: np.void, tick: int) -> bool:
    """Stunned or rooted: it cannot move by itself. Others can still push it."""
    return bool(tick < unit["stunned_until"] or tick < unit["rooted_until"])


@njit(cache=True)
def heroes_walk(entities: Records, commands: Records, tick: int) -> None:
    for slot in range(len(commands)):
        hero, command = entities[slot], commands[slot]
        walks = command["move_x"] != 0.0 or command["move_y"] != 0.0
        if walks or command["action"] not in (Action.NONE, Action.RECALL, Action.BUY):
            hero["recall_at"] = 0
        if hero["hp"] <= 0.0 or held(hero, tick):
            continue
        if tick < hero["dash_until"]:
            hero["x"] += hero["dash_x"]
            hero["y"] += hero["dash_y"]
        elif tick >= hero["locked_until"]:
            length = math.sqrt(command["move_x"] ** 2 + command["move_y"] ** 2)
            distance = hero["move_speed"] * DT / max(length, 1.0)
            hero["x"] += command["move_x"] * distance
            hero["y"] += command["move_y"] * distance


@njit(cache=True)
def pushes(entities: Records, tick: int) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """How far each walking unit has to give way. Both units of a pair give way by half.

    Dashing units pass through others. Pushes by the own team, by the enemy and by creatures are
    summed apart: floating-point sums depend on order, and this keeps the two sides exact mirrors.
    """
    n = len(entities)
    push = np.zeros((n, 3, 2))  # unit, by enemies, allies or creatures, x and y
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
            by_b, by_a = group(a["team"], b["team"]), group(b["team"], a["team"])
            push[i, by_b, 0] += dx
            push[i, by_b, 1] += dy
            push[j, by_a, 0] -= dx
            push[j, by_a, 1] -= dy
    # Swapping blue and red swaps the first two groups at most, which leaves this sum the same.
    return (
        push[:, 0, 0] + push[:, 1, 0] + push[:, 2, 0],
        push[:, 0, 1] + push[:, 1, 1] + push[:, 2, 1],
    )


@njit(cache=True)
def group(team: int, other: int) -> int:
    """0 for an enemy, 1 for an ally, 2 for a creature. A creature counts blue as 0, red as 1."""
    if other == NEUTRAL:
        return 2
    return int(other) if team == NEUTRAL else int(team == other)


@njit(cache=True)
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


@njit(cache=True)
def keep_out_of_river(
    unit: np.void, before_x: float, before_y: float, rules: np.void, tick: int
) -> None:
    """Back to where it came from: onto the bank, or onto the bridge. It slides along either.

    Whoever walks against the bank finds the bridge: what the bank takes of a step is walked along
    it instead. A dash just ends there.
    """
    bank, room = rules["river"] + unit["radius"], rules["bridge"] - unit["radius"]
    middle = river_x(unit["y"])
    if rules["river"] == 0.0 or abs(unit["x"] - middle) >= bank:
        return
    if abs(unit["y"] - nearest_lane(unit["y"], rules)) <= room:
        return
    lane = nearest_lane(before_y, rules)
    if abs(before_y - lane) <= room + 1e-9:  # rounding must not throw it from the bridge
        unit["y"] = min(max(unit["y"], lane - room), lane + room)
        return
    shore = bank if before_x >= river_x(before_y) else -bank
    if tick >= unit["dash_until"]:
        step = math.sqrt((unit["x"] - before_x) ** 2 + (unit["y"] - before_y) ** 2)
        lost = abs(unit["x"] - middle - shore)
        along = unit["y"] - before_y + (lost if lane > before_y else -lost)
        unit["y"] = before_y + min(max(along, -step), step)
    unit["x"] = river_x(unit["y"]) + shore
