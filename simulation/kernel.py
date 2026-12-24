"""The compiled inner loop. Plain loops over records, so it also runs with NUMBA_DISABLE_JIT=1.

No fastmath: it would let the compiler reorder arithmetic and break reproducibility.
No cache=True: numba only watches this file, so after a change to config.py or contracts.py it
would silently keep running with the old constants. Compiling takes under a second.
"""

import math

from numba import njit

from simulation.config import DT
from simulation.contracts import Action, Kind, Outcome, Records, Team


@njit
def advance(entities: Records, commands: Records, half_length: float, half_width: float) -> Outcome:
    """Advance every unit by one tick in place. Raises before changing anything."""
    for command in commands:
        if not (math.isfinite(command["move_x"]) and math.isfinite(command["move_y"])):
            raise ValueError("move must be finite")
        if command["action"] != Action.NONE:
            raise NotImplementedError("attacks and abilities arrive in Milestone 1")

    for slot in range(len(commands)):
        hero, command = entities[slot], commands[slot]
        if hero["hp"] <= 0.0:
            continue
        length = math.sqrt(command["move_x"] ** 2 + command["move_y"] ** 2)
        distance = hero["move_speed"] * DT / max(length, 1.0)
        limit_x, limit_y = half_length - hero["radius"], half_width - hero["radius"]
        hero["x"] = min(max(hero["x"] + command["move_x"] * distance, -limit_x), limit_x)
        hero["y"] = min(max(hero["y"] + command["move_y"] * distance, -limit_y), limit_y)

    blue_lost = red_lost = False
    for unit in entities:
        if unit["kind"] == Kind.BASE and unit["hp"] <= 0.0:
            if unit["team"] == Team.BLUE:
                blue_lost = True
            else:
                red_lost = True
    if blue_lost and red_lost:
        return Outcome.DRAW
    if blue_lost:
        return Outcome.RED_WIN
    if red_lost:
        return Outcome.BLUE_WIN
    return Outcome.ONGOING
