"""What one hero can choose, which choices are possible now, and what they mean for the game.

A decision has three parts: a direction to walk, an action, and a target for that action. The target
is a row of the enemy units in the observation, or for BUY the number of the item. Masks remove what
cannot work: what the rules forbid, and a Lance at someone beyond its range. They never remove what
is merely a bad idea.

With one exception: whoever has chosen Recall sees it through, unless it is hit. An agent that tries
things out would otherwise have to stand still by chance fifteen times in a row to come home once.
"""

import math

import numpy as np
import numpy.typing as npt
from numba import njit

from environment.observation import Slots
from simulation.abilities import (
    can_be_struck,
    can_recall,
    heals,
    is_aimed,
    is_ready,
    missile,
)
from simulation.combat import can_attack, gap
from simulation.config import DECISION_TICKS
from simulation.contracts import ITEMS, Action, Hero, Records
from simulation.items import can_buy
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
    me, deadline = entities[slot], tick + DECISION_TICKS
    for item in range(ITEMS):
        targets[Action.BUY, item] = me["recall_at"] == 0 and can_buy(me, item, rules)
    actions[Action.BUY] = targets[Action.BUY].any()
    stunned = me["stunned_until"] >= deadline  # longer than an order is held
    if me["hp"] <= 0.0 or me["recall_at"] > 0 or stunned:
        fill_empty(targets)
        return
    moves[:] = True
    hero = me["hero"]
    near = False  # someone whom Quake would strike
    for row in range(len(enemies)):
        other = enemies[row]
        if other < 0:
            continue
        enemy = entities[other]
        targets[Action.ATTACK, row] = can_attack(entities, slot, other)
        if not can_be_struck(entities, slot, other):
            continue
        near |= gap(me, enemy) <= rules["quake_radius"]
        for kind in (Action.ABILITY_1, Action.ULTIMATE):
            near_enough = gap(me, enemy) <= reach(me, kind, rules)
            targets[kind, row] = near_enough and takes_target(hero, kind)
    actions[Action.ATTACK] = me["attack_ready"] < deadline and targets[Action.ATTACK].any()
    for action in range(Action.ABILITY_1, Action.RECALL):
        useful = True
        if takes_target(hero, action):
            useful = targets[action].any()
        elif action == Action.ABILITY_1:
            useful = near
        elif action in (Action.SELF_HEAL, Action.AREA_HEAL):
            useful = heals(entities, rules, slot, action)
        actions[action] = useful and is_ready(me, action, rules, deadline - 1)
    actions[Action.RECALL] = can_recall(me, rules, tick)
    fill_empty(targets)


@njit(cache=True)
def fill_empty(targets: Flags) -> None:
    """Allow row 0 where there is nothing to choose: there is no target, or the action is off."""
    for action in range(len(targets)):
        if not targets[action].any():
            targets[action, 0] = True


@njit(cache=True)
def takes_target(hero: int, action: int) -> bool:
    """Whether a decision for this action names an enemy. Slipstep goes where the hero walks."""
    if action == Action.ATTACK:
        return True
    return is_aimed(hero, action) and action != Action.ABILITY_2


@njit(cache=True)
def reach(me: np.void, action: int, rules: np.void) -> float:
    """How wide the gap to an enemy can be for an ability with a target to touch it."""
    if action == Action.ABILITY_1:
        _, far, size, _ = missile(me["hero"], rules)
        return far + size - float(me["radius"])
    if me["hero"] == Hero.BASTION:
        return float(rules["avalanche_range"] + rules["avalanche_radius"])
    return float(rules["lancefall_range"] + rules["lancefall_radius"] - me["radius"])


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
    if action == Action.ABILITY_2:
        command["aim_x"], command["aim_y"] = command["move_x"], command["move_y"]
    elif action == Action.RECALL:
        command["move_x"], command["move_y"] = 0.0, 0.0
    elif action == Action.BUY:
        command["target"] = target
    elif takes_target(me["hero"], action):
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
    if command["action"] == Action.BUY and targets[Action.BUY, command["target"]]:
        decision[1], decision[2] = Action.BUY, command["target"]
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
    if not takes_target(me["hero"], action):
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
