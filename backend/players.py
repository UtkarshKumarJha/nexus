"""Who can control a hero in a live match: a scripted bot, a trained agent or a person."""

from collections.abc import Callable

import numpy as np
import torch

from agents.checkpoints import find_checkpoint, load_policy
from agents.policy import Policy, Views
from agents.scripted import Bot, hunter, idle, pusher, random
from backend.human import Human
from environment.seat import Seat
from simulation import MatchState

HUMAN = "human"
BOTS: dict[str, Bot] = {"idle": idle, "random": random, "pusher": pusher, "hunter": hunter}

# (match, seat, seed of the match, command to fill in)
type Controller = Callable[[MatchState, Seat, int, np.void], None]


def controller(name: str) -> Controller:
    """A bot by its name, `human`, or the trained agent in `run` or `run@update`."""
    if name == HUMAN:
        return Human()
    return scripted(BOTS[name]) if name in BOTS else learned(load_policy(find_checkpoint(name)))


def scripted(bot: Bot) -> Controller:
    def decide(match: MatchState, seat: Seat, seed: int, command: np.void) -> None:
        bot(match.entities, match.rules, match.tick, seat.slot, seed, command)

    return decide


def learned(policy: Policy) -> Controller:
    """The agent sees and does exactly what it could in training."""

    @torch.no_grad()
    def decide(match: MatchState, seat: Seat, seed: int, command: np.void) -> None:
        views = Views(*(torch.from_numpy(part)[None] for part in seat.look(match)))
        decisions, _ = policy.act(views)
        seat.order(match, decisions[0].tolist(), command)

    return decide
