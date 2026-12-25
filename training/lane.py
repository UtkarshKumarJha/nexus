"""The learner's side of the matches: PyTorch tensors for its seats, and a tally of results."""

from collections import Counter
from collections.abc import Iterator

import numpy as np
import numpy.typing as npt
import torch
from torch import Tensor

from agents.actor import Actor
from agents.policy import Policy, Views
from simulation import Outcome
from training.vector import Matches, Player


class Lane:
    """Every seat held by the learner is one decision maker.

    `rivals` are the agents that play the PAST seats, by version. They share those seats equally.
    """

    def __init__(self, matches: Matches, rivals: dict[int, Actor] | None = None) -> None:
        self.matches = matches
        self.rivals = rivals or {}
        self.seats = matches.players == Player.LEARNER
        self.results: Counter[tuple[Player, str]] = Counter()  # since it was last cleared
        self.against: Counter[tuple[int, str]] = Counter()  # the same for each rival

    def new_policy(self, hidden: int) -> Policy:
        """An untrained policy of the right shape."""
        views = self.views()
        features, moves = views.observations.shape[1], views.moves.shape[1]
        actions, targets = views.targets.shape[1:]
        team = self.matches.config.heroes_per_team
        return Policy(features, moves, actions, targets, hidden, team)

    def views(self) -> Views:
        m = self.matches
        seen = (m.observations, m.move_masks, m.action_masks, m.target_masks)
        return Views(*(torch.from_numpy(part[self.seats]) for part in seen))  # this copies

    def overview(self) -> Tensor:
        """The views of each decision maker's whole team, its own first."""
        seen, size = self.matches.observations, self.matches.config.heroes_per_team
        # Teammates sit two seats apart, so moving everyone by 2 puts the next one in front.
        team = [np.roll(seen, -2 * step, axis=1) for step in range(size)]
        return torch.from_numpy(np.concatenate(team, axis=2)[self.seats])

    def advice(self) -> Tensor:
        """What the pusher would decide now in the learner's place, (B, 3)."""
        return torch.from_numpy(self.matches.advice()[self.seats])

    def decide(
        self, agent: Actor, seats: npt.NDArray[np.bool_], everyone: npt.NDArray[np.int64]
    ) -> None:
        """Let an agent fill in the decisions of these seats, (match, seat, 3)."""
        m, rows = self.matches, np.flatnonzero(seats)
        seen = (m.observations, m.move_masks, m.action_masks, m.target_masks)
        flat = [part.reshape(-1, *part.shape[2:]) for part in seen]
        luck = torch.rand((len(rows), 3), dtype=torch.float64).numpy()  # saved with every run
        agent.act(flat, rows, luck, everyone.reshape(-1, 3))

    def step(self, decisions: Tensor) -> tuple[Tensor, Tensor]:
        everyone = np.zeros((*self.seats.shape, 3), np.int64)
        everyone[self.seats] = decisions.numpy()
        over = self.play(everyone)
        rewards = self.matches.reward_parts.sum(axis=2)[self.seats]
        ended = np.broadcast_to(over[:, None], self.seats.shape)[self.seats]
        return torch.from_numpy(rewards).float(), torch.from_numpy(ended)

    def play(self, everyone: npt.NDArray[np.int64]) -> npt.NDArray[np.bool_]:
        """Add what the rivals decide, and play. Returns which matches ended."""
        for rival, seats in self._rival_seats():
            self.decide(rival, seats, everyone)
        over = self.matches.step(everyone)
        for match in np.flatnonzero(over):
            self._count(int(match))
        return over

    def _rival_seats(self) -> Iterator[tuple[Actor, npt.NDArray[np.bool_]]]:
        versions, past = self._versions(), self.matches.players == Player.PAST
        for version, rival in self.rivals.items():
            seats = past & (versions == version)[:, None]
            if seats.any():
                yield rival, seats

    def _versions(self) -> npt.NDArray[np.int64]:
        """Which version plays in each match. Only means something where a rival plays."""
        pair = np.cumsum((self.matches.players == Player.PAST).any(axis=1)) - 1
        versions = np.array([*self.rivals] or [-1])
        return versions[pair // 2 % len(versions)]  # neighbours have it on opposite sides

    def _count(self, match: int) -> None:
        outcome = self.matches.outcomes[match]
        for seat in np.flatnonzero(self.seats[match]):
            won = Outcome.BLUE_WIN if seat % 2 == 0 else Outcome.RED_WIN
            result = "draw" if outcome == Outcome.DRAW else "win" if outcome == won else "loss"
            opponent = Player(self.matches.players[match, seat ^ 1])
            self.results[opponent, result] += 1
            if opponent == Player.PAST:
                self.against[int(self._versions()[match]), result] += 1
