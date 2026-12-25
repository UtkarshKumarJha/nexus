"""What a team sees. With fog, it sees what is near one of its living units, and all buildings.

Fog hides information and changes nothing else: every attack reaches less far than its owner sees.
"""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import Kind, Records


@njit(cache=True)
def sight(unit: np.void, rules: np.void) -> float:
    """How far a unit sees, measured from its centre."""
    if unit["kind"] == Kind.HERO:
        return float(rules["hero_sight"])
    if unit["kind"] in (Kind.TOWER, Kind.BASE):
        return float(rules["building_sight"])
    return float(rules["wave_sight"] if unit["kind"] == Kind.MINION else 0.0)


@njit(cache=True)
def sees_place(entities: Records, rules: np.void, team: int, x: float, y: float) -> bool:
    if rules["fog"] == 0:
        return True
    for unit in entities:
        if unit["team"] == team and unit["hp"] > 0.0:
            reach = sight(unit, rules)
            if (unit["x"] - x) ** 2 + (unit["y"] - y) ** 2 <= reach * reach:
                return True
    return False


@njit(cache=True)
def sees(entities: Records, rules: np.void, team: int, slot: int) -> bool:
    unit = entities[slot]
    if unit["team"] == team or unit["kind"] in (Kind.TOWER, Kind.BASE):
        return True
    return bool(sees_place(entities, rules, team, unit["x"], unit["y"]))


@njit(cache=True)
def visible(entities: Records, rules: np.void, team: int) -> npt.NDArray[np.bool_]:
    """For every slot, whether the team sees the unit in it."""
    result = np.zeros(len(entities), np.bool_)
    for slot in range(len(entities)):
        result[slot] = entities[slot]["hp"] > 0.0 and sees(entities, rules, team, slot)
    return result
