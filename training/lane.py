"""The learner's side of the matches: PyTorch tensors for its seats, and a tally of results."""

from collections import Counter

import numpy as np
import numpy.typing as npt
import torch
from torch import Tensor

from agents.actor import Actor, together
from agents.policy import Policy, Views
from simulation import Action, Outcome
from training.vector import Matches, Player

# How much less likely an untrained agent tries these, as logits. With an even chance it would
# recall as soon as it leaves its base and never see the enemy, and waste every heal on a scratch.
SELDOM = {Action.RECALL: 5.0, Action.SELF_HEAL: 2.0, Action.AREA_HEAL: 2.0}


class Lane:
    """Every seat held by the learner is one decision maker.

    `rivals` are the agents that play the PAST seats, by version. They share those seats equally.
    """

    def __init__(self, matches: Matches, rivals: dict[int, Actor] | None = None) -> None:
        self.matches = matches
        self.seats = matches.players == Player.LEARNER
        self.results: Counter[tuple[Player, str]] = Counter()  # since it was last cleared
        self.against: Counter[tuple[int, str]] = Counter()  # the same for each rival
        self.meet(rivals or {})

    def meet(self, rivals: dict[int, Actor]) -> None:
        """Play against these from now on."""
        self.rivals = rivals
        past = self.matches.players == Player.PAST
        # Which rival plays in each match. Only means something where one plays.
        pair = np.cumsum(past.any(axis=1)) - 1
        self.rival = pair // 2 % max(len(rivals), 1)  # neighbours have it on opposite sides
        rows = np.flatnonzero(past)
        which = self.rival[rows // past.shape[1]]
        order = np.argsort(which, kind="stable")  # one rival after another: its numbers stay near
        self._past, self._which = rows[order], which[order]
        self._together = together([*rivals.values()]) if rivals else None

    def new_policy(self, hidden: int) -> Policy:
        """An untrained policy of the right shape."""
        views = self.views()
        features, moves = views.observations.shape[1], views.moves.shape[1]
        actions, targets = views.targets.shape[1:]
        team = self.matches.config.heroes_per_team
        policy = Policy(features, moves, actions, targets, hidden, team)
        with torch.no_grad():
            for action, less in SELDOM.items():
                policy.actor[-1].get_parameter("bias")[moves + action] = -less
        return policy

    def views(self) -> Views:
        m = self.matches
        seen = (m.observations, m.move_masks, m.action_masks, m.target_masks)
        return Views(*(torch.from_numpy(part[self.seats]) for part in seen))  # this copies

    def teams(self) -> Tensor:
        """The numbers of the decision makers on each one's team, its own first."""
        numbers, size = np.cumsum(self.seats).reshape(self.seats.shape) - 1, self.seats.shape[1]
        # Teammates sit two seats apart, so moving everyone by 2 puts the next one in front.
        team = [np.roll(numbers, -seat, axis=1) for seat in range(0, size, 2)]
        return torch.from_numpy(np.stack(team, axis=2)[self.seats])

    def advice(self) -> Tensor:
        """What the pusher would decide now in the learner's place, (B, 3)."""
        return torch.from_numpy(self.matches.advice()[self.seats])

    def decide(
        self,
        agent: Actor,
        rows: npt.NDArray[np.int64],
        everyone: npt.NDArray[np.int64],
        which: npt.NDArray[np.int64] | None = None,
    ) -> None:
        """Let an agent fill in the decisions, (match, seat, 3), of the seats with these numbers."""
        m = self.matches
        seen = (m.observations, m.move_masks, m.action_masks, m.target_masks)
        flat = [part.reshape(-1, *part.shape[2:]) for part in seen]
        luck = torch.rand((len(rows), 3), dtype=torch.float64).numpy()  # saved with every run
        agent.act(flat, rows, luck, everyone.reshape(-1, 3), which)

    def step(self, decisions: Tensor) -> tuple[Tensor, Tensor]:
        everyone = np.zeros((*self.seats.shape, 3), np.int64)
        everyone[self.seats] = decisions.numpy()
        over = self.play(everyone)
        rewards = self.matches.reward_parts.sum(axis=2)[self.seats]
        ended = np.broadcast_to(over[:, None], self.seats.shape)[self.seats]
        return torch.from_numpy(rewards).float(), torch.from_numpy(ended)

    def play(self, everyone: npt.NDArray[np.int64]) -> npt.NDArray[np.bool_]:
        """Add what the rivals decide, and play. Returns which matches ended."""
        if self._together is not None:
            self.decide(self._together, self._past, everyone, self._which)
        over = self.matches.step(everyone)
        for match in np.flatnonzero(over):
            self._count(int(match))
        return over

    def _count(self, match: int) -> None:
        outcome = self.matches.outcomes[match]
        for seat in np.flatnonzero(self.seats[match]):
            won = Outcome.BLUE_WIN if seat % 2 == 0 else Outcome.RED_WIN
            result = "draw" if outcome == Outcome.DRAW else "win" if outcome == won else "loss"
            opponent = Player(self.matches.players[match, seat ^ 1])
            self.results[opponent, result] += 1
            if opponent == Player.PAST:
                self.against[[*self.rivals][self.rival[match]], result] += 1
