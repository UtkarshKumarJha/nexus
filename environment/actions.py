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
from simulation.abilities import can_be_struck, is_ready, missile
from simulation.combat import can_attack, gap
from simulation.config import DECISION_TICKS
from simulation.contracts import Action, Hero, Records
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


@njit(cache=True)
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
    _, reach, size, _ = missile(me["hero"], rules)
    near = False  # someone whom an ability without a target would strike
    for row in range(len(enemies)):
        other = enemies[row]
        if other < 0:
            continue
        enemy = entities[other]
        near |= can_be_struck(entities, slot, other) and gap(me, enemy) <= rules["quake_radius"]
        targets[Action.ATTACK, row] = can_attack(entities, slot, other)
        targets[Action.ABILITY_1, row] = (
            can_be_struck(entities, slot, other) and gap(me, enemy) + me["radius"] <= reach + size
        )
    if me["hero"] == Hero.BASTION:
        targets[Action.ABILITY_1, 0] = near
    actions[Action.ATTACK] = me["attack_ready"] < deadline and targets[Action.ATTACK].any()
    actions[Action.ABILITY_1] = (
        is_ready(me, Action.ABILITY_1, rules, deadline - 1) and targets[Action.ABILITY_1].any()
    )
    actions[Action.ABILITY_2] = is_ready(me, Action.ABILITY_2, rules, deadline - 1)
    for action in (Action.ATTACK, Action.ABILITY_1):
        if not targets[action].any():
            targets[action, 0] = True  # never read: the action itself is masked


@njit(cache=True)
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
    if action == Action.ABILITY_1 and me["hero"] == Hero.BASTION:
        return  # Quake strikes everyone around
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


@njit(cache=True)
def read_order(
    entities: Records,
    slot: int,
    enemies: Slots,
    actions: Flags,
    targets: Flags,
    command: np.void,
    decision: Slots,
) -> None:
    """The reverse of `give_order`: the possible decision that comes closest to a bot's command."""
    me = entities[slot]
    decision[:] = 0
    if me["hp"] <= 0.0:
        return
    forward = -side(me)
    x, y = command["move_x"] * forward, command["move_y"] * forward
    if math.hypot(x, y) > 0.5:  # a decision lasts longer than such a short way
        along = [x * MOVES[move][0] + y * MOVES[move][1] for move in range(1, len(MOVES))]
        decision[0] = 1 + np.argmax(np.array(along))
    action = command["action"]
    if not actions[action]:
        return
    decision[1] = action
    if action not in (Action.ATTACK, Action.ABILITY_1):
        return
    best = -np.inf
    for row in range(len(enemies)):
        if not targets[action, row]:
            continue
        fit = 0.0
        if enemies[row] >= 0 and action == Action.ATTACK:
            fit = 1.0 if enemies[row] == command["target"] else 0.0
        elif enemies[row] >= 0:  # a bot aims at a point, a decision at a unit
            enemy = entities[enemies[row]]
            to_x, to_y = enemy["x"] - me["x"], enemy["y"] - me["y"]
            along_aim = to_x * command["aim_x"] + to_y * command["aim_y"]
            fit = along_aim / max(math.hypot(to_x, to_y), 1e-9)
        if fit > best:
            best, decision[2] = fit, row
