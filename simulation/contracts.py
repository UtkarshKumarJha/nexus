"""Data shared across the simulation boundary: what a unit is, and what a hero can be told to do.

Every field is 8 bytes, so records have no padding: equal states have equal bytes.
"""

from enum import IntEnum

import numpy as np
import numpy.typing as npt

type Records = npt.NDArray[np.void]


class Team(IntEnum):
    BLUE = 0
    RED = 1


class Kind(IntEnum):
    HERO = 0
    TOWER = 1
    BASE = 2


class Outcome(IntEnum):
    ONGOING = 0
    BLUE_WIN = 1
    RED_WIN = 2
    DRAW = 3


class Action(IntEnum):
    """What a hero does this tick besides moving. Only NONE is implemented before Milestone 1."""

    NONE = 0
    ATTACK = 1
    ABILITY_1 = 2
    ABILITY_2 = 3


ENTITY = np.dtype(
    [
        ("x", "f8"),
        ("y", "f8"),
        ("hp", "f8"),
        ("max_hp", "f8"),
        ("mana", "f8"),
        ("max_mana", "f8"),
        ("radius", "f8"),
        ("move_speed", "f8"),  # units per second
        ("attack_damage", "f8"),
        ("attack_range", "f8"),
        ("attack_period", "i8"),  # ticks
        ("kind", "i8"),
        ("team", "i8"),
    ]
)

# One record per hero per tick, from any controller: policy, script or human.
COMMAND = np.dtype(
    [
        ("move_x", "f8"),  # joystick vector; anything longer than 1 is treated as length 1
        ("move_y", "f8"),
        ("aim_x", "f8"),  # world direction, read only by aimed abilities
        ("aim_y", "f8"),
        ("action", "i8"),
        ("target", "i8"),  # entity slot, read only by targeted actions
    ]
)
