"""What one hero can choose, which choices are possible now, and what they mean for the game.

A decision has three parts: a direction to walk, an action, and a target for that action. The target
is a row of the enemy units in the observation. Masks remove what cannot work: what the rules
forbid, and a Lance at someone beyond its range. They never remove what is merely a bad idea.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from environment.observation import Slots
from simulation.combat import can_attack, gap
from simulation.config import DECISION_TICKS
from simulation.contracts import Action, Kind, Records
from simulation.movement import side

type Flags = npt.NDArray[np.bool_]

DIAGONAL = math.sqrt(0.5)
# As the hero sees it: stay, then eight directions counter-clockwise from "towards the enemy".
MOVES = (
    (0.0, 0.0),
    (1.0, 0.0),
    (DIAGONAL, DIAGONAL),
    (0.0, 1.0),
    (-DIAGONAL, DIAGONAL),
    (-1.0, 0.0),
    (-DIAGONAL, -DIAGONAL),
    (0.0, -1.0),
    (DIAGONAL, -DIAGONAL),
)


@njit
def find_masks(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    enemies: Slots,
    moves: Flags,
    actions: Flags,
    targets: Flags,
) -> None:
    """Which choices are possible. `targets[action]` holds the targets for each action.

    An order is held for DECISION_TICKS, so what becomes ready during that time is allowed.
    Actions without a target allow only row 0, which leaves nothing to choose.
    """
    moves[:], actions[:], targets[:, :] = False, False, False
    moves[0] = actions[Action.NONE] = True
    targets[Action.NONE, 0] = targets[Action.ABILITY_2, 0] = True
    me, deadline = entities[slot], tick + DECISION_TICKS
    if me["hp"] <= 0.0:
        targets[Action.ATTACK, 0] = targets[Action.ABILITY_1, 0] = True
        return
    moves[:] = True
    for row in range(len(enemies)):
        other = enemies[row]
        if other < 0:
            continue
        enemy = entities[other]
        targets[Action.ATTACK, row] = can_attack(entities, slot, other)
        targets[Action.ABILITY_1, row] = (
            enemy["kind"] not in (Kind.TOWER, Kind.BASE)
            and gap(me, enemy) + me["radius"] <= rules["lance_range"] + rules["lance_radius"]
        )
    actions[Action.ATTACK] = me["attack_ready"] < deadline and targets[Action.ATTACK].any()
    actions[Action.ABILITY_1] = (
        me["ability_1_ready"] < deadline
        and me["mana"] >= rules["lance_mana"]
        and targets[Action.ABILITY_1].any()
    )
    actions[Action.ABILITY_2] = (
        me["ability_2_ready"] < deadline and me["mana"] >= rules["slipstep_mana"]
    )
    for action in (Action.ATTACK, Action.ABILITY_1):
        if not targets[action].any():
            targets[action, 0] = True  # never read: the action itself is masked


@njit
def give_order(
    entities: Records,
    slot: int,
    enemies: Slots,
    move: int,
    action: int,
    target: int,
    command: np.void,
) -> None:
    """Translate a decision into a command. Choices without a living target become no action."""
    me = entities[slot]
    forward = -side(me)
    x, y = MOVES[move]
    command["move_x"], command["move_y"] = x * forward, y * forward
    command["aim_x"], command["aim_y"] = 0.0, 0.0
    command["action"], command["target"] = action, -1
    if action == Action.ABILITY_2:  # Slipstep goes where the hero is walking
        command["aim_x"], command["aim_y"] = command["move_x"], command["move_y"]
    elif action in (Action.ATTACK, Action.ABILITY_1):
        other = enemies[target]
        if other < 0:
            command["action"] = Action.NONE
            return
        command["target"] = other
        command["aim_x"] = entities[other]["x"] - me["x"]
        command["aim_y"] = entities[other]["y"] - me["y"]
