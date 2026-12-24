"""The learner's side of the matches: PyTorch tensors for its seats, and a tally of results."""

from collections import Counter

import numpy as np
import torch
from torch import Tensor

from agents.policy import Policy, Views
from simulation import Outcome
from training.vector import Matches, Player


class Lane:
    """Every seat held by the learner is one decision maker."""

    def __init__(self, matches: Matches) -> None:
        self.matches = matches
        self.seats = matches.players == Player.LEARNER
        self.results: Counter[tuple[Player, str]] = Counter()  # since it was last cleared

    def new_policy(self, hidden: int) -> Policy:
        """An untrained policy of the right shape."""
        views = self.views()
        actions, targets = views.targets.shape[1:]
        return Policy(views.observations.shape[1], views.moves.shape[1], actions, targets, hidden)

    def views(self) -> Views:
        m, seats = self.matches, self.seats
        seen = (m.observations, m.move_masks, m.action_masks, m.target_masks)
        return Views(*(torch.from_numpy(part[seats]) for part in seen))  # picking seats copies

    def step(self, decisions: Tensor) -> tuple[Tensor, Tensor]:
        everyone = np.zeros((*self.seats.shape, 3), np.int64)
        everyone[self.seats] = decisions.numpy()
        over = self.matches.step(everyone)
        for match in np.flatnonzero(over):
            self._count(int(match))
        rewards = self.matches.reward_parts.sum(axis=2)[self.seats]
        ended = np.broadcast_to(over[:, None], self.seats.shape)[self.seats]
        return torch.from_numpy(rewards).float(), torch.from_numpy(ended)

    def _count(self, match: int) -> None:
        outcome = self.matches.outcomes[match]
        for seat in np.flatnonzero(self.seats[match]):
            won = Outcome.BLUE_WIN if seat == 0 else Outcome.RED_WIN
            result = "draw" if outcome == Outcome.DRAW else "win" if outcome == won else "loss"
            self.results[Player(self.matches.players[match, 1 - seat]), result] += 1
