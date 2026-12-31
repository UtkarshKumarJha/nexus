"""Shorthand for setting up situations and giving orders in tests."""

import numpy as np
import numpy.typing as npt

from simulation import COMMAND, EVENT, Action, EventKind, MatchState, step

type Records = npt.NDArray[np.void]
type Order = tuple[float, float, float, float, int, int]

BLUE_HERO, RED_HERO, BLUE_TOWER, RED_TOWER, BLUE_BASE, RED_BASE = range(6)


def order(
    move: tuple[float, float] = (0, 0),
    action: Action = Action.NONE,
    target: int = -1,
    aim: tuple[float, float] = (0, 0),
) -> Order:
    return (*move, *aim, action, target)


STAY = order()


def orders(blue: Order = STAY, red: Order = STAY) -> Records:
    return np.array([blue, red], COMMAND)


def made_up(*events: tuple[EventKind, int, int, float]) -> Records:
    """Events that never happened: kind, source, target and amount."""
    return np.array([(*event, 0) for event in events], EVENT)


def attack(target: int) -> Order:
    return order(action=Action.ATTACK, target=target)


def lance(x: float, y: float) -> Order:
    return order(action=Action.ABILITY_1, aim=(x, y))


def slipstep(x: float, y: float) -> Order:
    return order(action=Action.ABILITY_2, aim=(x, y))


def place(state: MatchState, slot: int, x: float, y: float) -> None:
    state.entities["x"][slot], state.entities["y"][slot] = x, y


def position(state: MatchState, slot: int) -> npt.NDArray[np.float64]:
    return np.array([state.entities["x"][slot], state.entities["y"][slot]])


def play(state: MatchState, ticks: int, blue: Order = STAY, red: Order = STAY) -> list[Records]:
    """Hold the same orders for a number of ticks. Returns the events of each tick."""
    log = []
    for _ in range(ticks):
        step(state, orders(blue, red))
        log.append(state.events)
    return log
