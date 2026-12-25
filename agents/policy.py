"""The neural network that plays: small, for CPUs, with separate parts for acting and judging."""

import math
from typing import NamedTuple

import torch
from torch import Tensor, nn

from agents.actor import Actor

FORBIDDEN = -1e9  # as a logit: probability zero, without the NaNs of minus infinity


class Views(NamedTuple):
    """What a batch of heroes sees and may do. B is the batch, T the number of target rows."""

    observations: Tensor  # (B, features), float
    moves: Tensor  # (B, 9), bool
    actions: Tensor  # (B, 4), bool
    targets: Tensor  # (B, 4, T), bool: the possible targets for each action

    def pick(self, rows: Tensor) -> "Views":
        return Views(*(part[rows] for part in self))


class Policy(nn.Module):
    """Chooses a direction, then an action, then a target for that action.

    The actor sees one hero's view. The critic is only needed in training and may see more: the
    views of `team` heroes side by side.
    """

    def __init__(
        self,
        features: int,
        moves: int,
        actions: int,
        targets: int,
        hidden: int = 128,
        team: int = 1,
    ) -> None:
        super().__init__()
        self.sizes = {
            "features": features,
            "moves": moves,
            "actions": actions,
            "targets": targets,
            "hidden": hidden,
            "team": team,
        }
        self.actor = _network(features, hidden, moves + actions + actions * targets)
        self.critic = _network(features * team, hidden, 1)

    def act(self, views: Views, greedy: bool = False) -> tuple[Tensor, Tensor]:
        """Decisions (B, 3) and the logarithm of their probability (B)."""
        moves, actions, targets = self._choices(views)
        move, action = _draw(moves, greedy), _draw(actions, greedy)
        target = _draw(targets[torch.arange(len(action)), action], greedy)
        decisions = torch.stack((move, action, target), dim=1)
        return decisions, _log_probability(moves, actions, targets, decisions)

    def judge(self, views: Views, decisions: Tensor) -> tuple[Tensor, Tensor]:
        """Log-probability and entropy, both (B), of decisions that were made earlier."""
        moves, actions, targets = self._choices(views)
        by_action = -(targets.exp() * targets).sum(2)
        entropy = -(moves.exp() * moves).sum(1) - (actions.exp() * actions).sum(1)
        entropy = entropy + (actions.exp() * by_action).sum(1)
        return _log_probability(moves, actions, targets, decisions), entropy

    def player(self) -> Actor:
        """The same agent as it is now, without PyTorch: it only plays."""
        layers = [layer for layer in self.actor if isinstance(layer, nn.Linear)]
        parts = [
            part.detach().numpy().T[None].copy("C") for x in layers for part in (x.weight, x.bias)
        ]
        return Actor(self.sizes, tuple(parts))  # type: ignore[arg-type]

    def value(self, overview: Tensor) -> Tensor:
        """The expected discounted reward (B) from what the team sees, (B, team * features)."""
        value: Tensor = self.critic(overview).squeeze(1)
        return value

    def _choices(self, views: Views) -> tuple[Tensor, Tensor, Tensor]:
        """Log-probabilities of moves (B, 9), actions (B, 4) and targets by action (B, 4, T)."""
        seen, known = views.observations.shape[1], self.sizes["features"]
        if seen != known:
            raise ValueError(
                f"this agent sees {known} numbers, but this game shows {seen}: it was trained for "
                "another map, team size or version (--map, --heroes)"
            )
        moves, actions = self.sizes["moves"], self.sizes["actions"]
        logits = self.actor(views.observations)
        return (
            _masked(logits[:, :moves], views.moves),
            _masked(logits[:, moves : moves + actions], views.actions),
            _masked(logits[:, moves + actions :].view(views.targets.shape), views.targets),
        )


def _network(inputs: int, hidden: int, outputs: int) -> nn.Sequential:
    """Starts with outputs close to zero: no favourite action, and no expected reward.

    A critic that starts with large random guesses misleads the actor. Many agents learned to hide.
    """
    layers = [nn.Linear(inputs, hidden), nn.Linear(hidden, hidden), nn.Linear(hidden, outputs)]
    for layer, scale in zip(layers, (math.sqrt(2), math.sqrt(2), 0.01), strict=True):
        nn.init.orthogonal_(layer.weight, scale)
        nn.init.zeros_(layer.bias)
    return nn.Sequential(layers[0], nn.Tanh(), layers[1], nn.Tanh(), layers[2])


def _masked(logits: Tensor, allowed: Tensor) -> Tensor:
    return logits.masked_fill(~allowed, FORBIDDEN).log_softmax(-1)


def _draw(log_probabilities: Tensor, greedy: bool) -> Tensor:
    if greedy:
        return log_probabilities.argmax(1)
    noise = -torch.log(-torch.log(torch.rand_like(log_probabilities).clamp(1e-10, 1 - 1e-7)))
    return (log_probabilities + noise).argmax(1)


def _log_probability(moves: Tensor, actions: Tensor, targets: Tensor, decisions: Tensor) -> Tensor:
    rows = torch.arange(len(decisions))
    move, action, target = decisions.unbind(1)
    return moves[rows, move] + actions[rows, action] + targets[rows, action, target]
