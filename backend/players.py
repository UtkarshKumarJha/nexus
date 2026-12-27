"""Who can control a hero in a live match: a scripted bot, a trained agent or a person."""

from collections.abc import Callable

import numpy as np

from agents.actor import Actor, load_actor
from agents.checkpoints import find_checkpoint
from agents.scripted import Bot, archer, hunter, idle, pusher, random
from backend.human import Human
from environment.seat import Seat
from simulation import MatchState

HUMAN = "human"
BOTS: dict[str, Bot] = {
    "idle": idle,
    "random": random,
    "pusher": pusher,
    "hunter": hunter,
    "archer": archer,
}

# (match, seat, seed of the match, command to fill in)
type Controller = Callable[[MatchState, Seat, int, np.void], None]


def controller(name: str) -> Controller:
    """A bot by its name, `human`, or the trained agent in `run` or `run@update`."""
    if name == HUMAN:
        return Human()
    return scripted(BOTS[name]) if name in BOTS else learned(load_actor(find_checkpoint(name)))


def scripted(bot: Bot) -> Controller:
    def decide(match: MatchState, seat: Seat, seed: int, command: np.void) -> None:
        bot(match.entities, match.rules, match.tick, seat.slot, seed, command)

    return decide


def learned(agent: Actor) -> Controller:
    """The agent sees and does exactly what it could in training."""
    random, row, decision = (
        np.random.default_rng(),
        np.zeros(1, np.int64),
        np.zeros((1, 3), np.int64),
    )

    def decide(match: MatchState, seat: Seat, seed: int, command: np.void) -> None:
        views = [part[None] for part in seat.look(match)]
        agent.act(views, row, random.random((1, 3)), decision)
        seat.order(match, decision[0], command)

    return decide
