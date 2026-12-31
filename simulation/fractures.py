"""An ability opens a hero up for a moment, and the next attack on it strikes there.

Whoever is hit by an ability of the other team is *cracked* for `fracture_time`. The first attack of
an enemy hero in that time, its own or a teammate's, does more damage and closes the crack. So an
attack right after an ability pays, and most of all between teammates.
"""

import numpy as np
from numba import njit

from simulation.contracts import EventKind, Kind, Records
from simulation.events import Log, emit


@njit(cache=True)
def crack(entities: Records, rules: np.void, tick: int, source: int, target: int) -> None:
    unit = entities[target]
    if unit["kind"] == Kind.HERO:
        unit["cracked_until"], unit["cracked_by"] = tick + 1 + rules["fracture_time"], source


@njit(cache=True)
def strike_fracture(
    entities: Records, log: Log, rules: np.void, tick: int, source: int, target: int
) -> float:
    """The damage that an attack does on top, if its victim is cracked."""
    attacker, victim = entities[source], entities[target]
    if attacker["kind"] != Kind.HERO or tick >= victim["cracked_until"]:
        return 0.0
    victim["cracked_until"] = tick
    more = rules["fracture_damage"] + (attacker["level"] - 1) * rules["fracture_per_level"]
    emit(log, EventKind.FRACTURE, source, target, more)
    return float(more)
