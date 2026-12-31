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


NEUTRAL = 2  # the team of creatures, which play for nobody


class Kind(IntEnum):
    HERO = 0
    TOWER = 1
    BASE = 2
    MINION = 3
    CAMP = 4  # a creature of the jungle
    WARDEN = 5  # the strong one in the middle


class Hero(IntEnum):
    KESTREL = 0  # a fragile ranged skirmisher
    BASTION = 1  # a sturdy protector who fights up close
    WILLOW = 2  # a supporter who heals and holds enemies in place


class Item(IntEnum):
    """What gold buys at home. What each does is in `items.py`."""

    WINDSTEEL = 0
    QUICKSTRING = 1
    FARSIGHT = 2
    BOOTS = 3
    PLATE = 4
    BLOODROOT = 5
    SPLINTER = 6
    BREAKER = 7


ITEMS = len(Item)  # compiled code cannot count them


class Outcome(IntEnum):
    ONGOING = 0
    BLUE_WIN = 1
    RED_WIN = 2
    DRAW = 3


class Action(IntEnum):
    """What a hero does this tick besides moving. An action that is not available does nothing."""

    NONE = 0
    ATTACK = 1
    ABILITY_1 = 2
    ABILITY_2 = 3
    ULTIMATE = 4  # from `ultimate_level` on
    SELF_HEAL = 5  # this and all that follows: the same for every hero
    AREA_HEAL = 6
    RECALL = 7  # stand still for `recall_time`, then be home
    BUY = 8  # an item, at home or while dead


class EventKind(IntEnum):
    DAMAGE = 0
    DEATH = 1
    RESPAWN = 2
    CAST = 3
    LEVEL_UP = 4
    HEAL = 5
    RECALL = 6  # a hero has come home
    GOLD = 7  # the target earned it from the death of the source
    BUY = 8
    FRACTURE = 9  # an attack struck where an ability had just hit: see `fractures.py`


ENTITY = np.dtype(
    [
        ("x", "f8"),
        ("y", "f8"),
        ("vx", "f8"),  # how it moved during the last tick, in units per second
        ("vy", "f8"),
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
        ("target", "i8"),  # whom a tower or minion goes for: an entity slot, or -1
        ("home_x", "f8"),  # where a creature lives
        ("home_y", "f8"),
        ("strong_until", "i8"),  # a hero deals more damage before this tick
        ("hero", "i8"),  # which hero this is
        ("stunned_until", "i8"),  # may do nothing before this tick
        ("rooted_until", "i8"),  # may not walk or dash
        ("shield", "f8"),  # absorbs this much damage
        ("shield_until", "i8"),
        ("shield_by", "i4"),  # the slot of the hero who gave it
        ("lane", "f8"),  # the y of the middle of a minion's lane
        ("lane_y", "f8"),  # its place in the formation: how far beside that middle
        ("spawned_at", "i8"),  # tells apart minions that use the same slot one after another
        # Ticks at which something becomes possible again.
        ("attack_ready", "i8"),
        ("ability_1_ready", "i8"),
        ("ability_2_ready", "i8"),
        ("ultimate_ready", "i8"),
        ("self_heal_ready", "i8"),
        ("area_heal_ready", "i8"),
        ("recall_at", "i8"),  # when a hero that recalls will be home; 0 if it does not
        ("ultimate_until", "i8"),  # the last tick in which its ultimate does something
        ("ultimate_x", "f8"),  # and where
        ("ultimate_y", "f8"),
        ("locked_until", "i8"),  # may walk again
        ("respawn_at", "i8"),
        ("dash_until", "i8"),
        ("dash_x", "f8"),  # units per tick
        ("dash_y", "f8"),
        ("kills", "i8"),  # enemy heroes killed, and own deaths, during the match
        ("deaths", "i8"),
        ("level", "i8"),  # heroes only, from 1
        ("experience", "f8"),
        ("bounty", "f8"),  # experience its death is worth
        ("prize", "f8"),  # and gold
        ("gold", "f8"),  # what a hero can spend
        ("items", "i8"),  # one bit for each Item that it owns
        ("cracked_until", "i8"),  # a hero whom an ability of its enemies has just hit
        ("cracked_by", "i8"),
        ("champion", "i8"),  # 1 for a minion that leads its wave
    ]
)

# One slot per hero: a Lance always lands before the same hero can throw the next.
PROJECTILE = np.dtype(
    [
        ("x", "f8"),
        ("y", "f8"),
        ("aim_x", "f8"),  # unit vector
        ("aim_y", "f8"),
        ("left", "f8"),  # distance it can still travel; none means the slot is free
    ]
)

# One record per hero per tick, from any controller: policy, script or human.
COMMAND = np.dtype(
    [
        ("move_x", "f8"),  # joystick vector; anything longer than 1 is treated as length 1
        ("move_y", "f8"),
        ("aim_x", "f8"),  # from the hero to where an ability goes. Only an ultimate ends there
        ("aim_y", "f8"),
        ("action", "i8"),
        ("target", "i8"),  # entity slot for ATTACK, Item for BUY, otherwise not read
    ]
)

# What happened during the last tick, in order.
EVENT = np.dtype(
    [
        ("kind", "i8"),
        ("source", "i8"),  # entity slot, or -1; for a death, who gets the credit
        ("target", "i8"),
        ("amount", "f8"),  # damage before it is limited by the hp left, hp that were healed, the
        # Action that was cast, the level that was reached, gold, or the Item that was bought
        ("action", "i8"),  # for damage: ATTACK, or the ability that did it
    ]
)
