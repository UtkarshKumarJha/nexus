"""A person's hero: turns clicks into the same commands that bots and agents give.

Clicking is comfort, not power. Walking to a point or into reach of a target only produces the
joystick vector and the attack that any controller could send.
"""

import math
from typing import Any

import numpy as np

from agents.scripted import best_target, walk_over_bridge
from environment.seat import Seat
from simulation import Action, MatchState
from simulation.combat import can_attack
from simulation.contracts import Item

ARRIVED = 0.2  # near enough to a clicked point
ABILITIES = {
    action.name.lower(): action for action in Action if Action.ABILITY_1 <= action <= Action.RECALL
}
ITEMS = {item.name.lower(): item for item in Item}


class OrderError(ValueError):
    """The message is not an order this server understands."""


class Human:
    """Remembers the last order and carries it out, one tick after another."""

    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        """Stand still, as at the start of a match."""
        self._walk_to: tuple[float, float] | None = None
        self._target = -1  # an entity slot
        self._spawned_at = 0  # tells whether the slot still holds the same minion
        self._cast: tuple[Action, float, float] | None = None
        self._buys: Item | None = None

    def order(self, match: MatchState, message: dict[str, Any]) -> None:
        """Take an order from a client. Anything malformed raises and changes nothing."""
        kind = message.get("order")
        if kind == "stop":
            self.forget()
        elif kind == "walk":
            self._walk_to, self._target = _point(message), -1
        elif kind == "attack":
            slot, spawned_at = _unit(match, message.get("target"))
            self._target, self._spawned_at, self._walk_to = slot, spawned_at, None
        elif isinstance(kind, str) and kind in ABILITIES:
            self._cast = (ABILITIES[kind], *_point(message))
            if self._cast[0] == Action.RECALL:  # whoever still wants to go somewhere breaks it
                self._walk_to, self._target = None, -1
        elif kind == "buy":
            item = message.get("item")
            if not isinstance(item, str) or item not in ITEMS:
                raise OrderError("item must be the name of one")
            self._buys = ITEMS[item]
        else:
            raise OrderError(f"unknown order: {kind!r}")

    def __call__(self, match: MatchState, seat: Seat, seed: int, command: np.void) -> None:
        units, me = match.entities, match.entities[seat.slot]
        command["move_x"] = command["move_y"] = command["aim_x"] = command["aim_y"] = 0.0
        command["action"], command["target"] = Action.NONE, -1
        if self._buys is not None:  # the rules refuse it if it cannot be bought now
            command["action"], command["target"], self._buys = Action.BUY, self._buys, None
            return
        if me["hp"] <= 0.0:
            self.forget()
            return
        if self._target >= 0:
            target = units[self._target]
            if target["hp"] <= 0.0 or target["spawned_at"] != self._spawned_at:
                self._target = -1
            elif can_attack(units, seat.slot, self._target):
                command["action"], command["target"] = Action.ATTACK, self._target
            else:
                _walk(command, match, me, float(target["x"]), float(target["y"]))
        elif self._walk_to is not None:
            if math.dist(self._walk_to, (me["x"], me["y"])) <= ARRIVED:
                self._walk_to = None
            else:
                _walk(command, match, me, *self._walk_to)
        elif me["recall_at"] == 0:  # standing around: hit whatever comes into reach
            near = int(best_target(units, seat.slot))
            if near >= 0:
                command["action"], command["target"] = Action.ATTACK, near
        if self._cast is not None:
            action, x, y = self._cast
            command["action"], self._cast = action, None
            command["aim_x"], command["aim_y"] = x - me["x"], y - me["y"]


def _walk(command: np.void, match: MatchState, me: np.void, x: float, y: float) -> None:
    command["move_x"], command["move_y"] = x - me["x"], y - me["y"]
    walk_over_bridge(me, match.rules, command)
    distance = max(math.hypot(command["move_x"], command["move_y"]), 1e-9)
    command["move_x"] /= distance  # full speed all the way
    command["move_y"] /= distance


def _point(message: dict[str, Any]) -> tuple[float, float]:
    x, y = message.get("x"), message.get("y")
    for number in (x, y):
        if not isinstance(number, int | float) or isinstance(number, bool):
            raise OrderError("x and y must be numbers")
        if not abs(number) < 1000.0:  # also refuses NaN
            raise OrderError("x and y must be on the map")
    return float(x), float(y)  # type: ignore[arg-type]


def _unit(match: MatchState, number: object) -> tuple[int, int]:
    """The slot that a client's unit id stands for, and when that unit appeared."""
    if not isinstance(number, int | float) or isinstance(number, bool) or number != number:
        raise OrderError("target must be the id of a unit")
    spawned_at, slot = divmod(int(number) if abs(number) < 1e12 else -1, len(match.entities))
    if spawned_at < 0 or match.entities["spawned_at"][slot] != spawned_at:
        raise OrderError("that unit does not exist any more")
    return slot, spawned_at
