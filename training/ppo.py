"""Proximal policy optimisation (Schulman et al., 2017) with generalised advantage estimation."""

from dataclasses import dataclass, field
from typing import Protocol

import torch
from torch import Tensor

from agents.policy import Policy, Views


class Game(Protocol):
    """A batch of B decision makers whose episodes start again by themselves."""

    def views(self) -> Views:
        """What each of them sees now."""

    def teams(self) -> Tensor:
        """Who plays together: the numbers of everybody on each one's team, itself first."""

    def advice(self) -> Tensor:
        """What a teacher would decide now, (B, 3). Only asked for in lessons."""

    def step(self, decisions: Tensor) -> tuple[Tensor, Tensor]:
        """Play decisions (B, 3). Returns rewards (B) and whether each episode ended (B)."""


@dataclass(frozen=True, slots=True)
class PPOConfig:
    steps: int = 128  # decisions per decision maker between updates
    discount: float = 0.995
    trace: float = 0.95  # lambda of the advantage estimate
    epochs: int = 4
    minibatch: int = 1024
    learning_rate: float = 3e-4  # at the start; a run lowers it to zero in a straight line
    clip: float = 0.2
    entropy: float = 0.001  # with 0.01, self-play became random and forgot how to win
    max_gradient: float = 0.5


@dataclass(slots=True)
class Rollout:
    """What happened during `steps` decisions, flattened to (steps * B, ...)."""

    views: Views
    observations: Tensor  # the same memory as in `views`, and one more step: where it stopped
    teams: Tensor  # (B, team)
    decisions: Tensor
    log_probabilities: Tensor
    advantages: Tensor = field(default_factory=Tensor)
    returns: Tensor = field(default_factory=Tensor)
    advice: Tensor | None = None

    def overview(self, rows: Tensor) -> Tensor:
        """What the critic may know: the views of the whole team side by side, the own one first.

        Put together when needed. Kept for every decision, it would take as much memory again for
        every member of a team.
        """
        who = rows % len(self.teams)
        return self.observations[(rows - who)[:, None] + self.teams[who]].flatten(1)


def advantages(rewards: Tensor, values: Tensor, over: Tensor, config: PPOConfig) -> Tensor:
    """How much better each decision went than expected, (steps, B).

    `values` has one more step than the others: the judgement of where the rollout stopped.
    An episode that ended has no future, so nothing is carried back across its end.
    """
    result, running = torch.zeros_like(rewards), torch.zeros(rewards.shape[1])
    for t in reversed(range(len(rewards))):
        future = config.discount * (~over[t])
        surprise = rewards[t] + future * values[t + 1] - values[t]
        running = surprise + future * config.trace * running
        result[t] = running
    return result


@torch.no_grad()
def collect(policy: Policy, game: Game, config: PPOConfig, lesson: bool = False) -> Rollout:
    """Let the policy play and remember everything the update needs."""
    views, teams, steps = game.views(), game.teams(), config.steps
    batch = len(teams)
    seen = Views(*(torch.empty((steps + 1, *part.shape), dtype=part.dtype) for part in views))
    decisions = torch.empty((steps, batch, 3), dtype=torch.long)
    advice = torch.empty_like(decisions) if lesson else None
    log_probabilities, rewards = torch.empty(steps, batch), torch.empty(steps, batch)
    over = torch.empty((steps, batch), dtype=torch.bool)
    for t in range(steps):
        for room, part in zip(seen, views, strict=True):
            room[t] = part
        if advice is not None:
            advice[t] = game.advice()
        decisions[t], log_probabilities[t] = policy.act(views)
        rewards[t], over[t] = game.step(decisions[t])
        views = game.views()
    seen.observations[steps] = views.observations
    rollout = Rollout(
        Views(*(part[:steps].flatten(0, 1) for part in seen)),
        seen.observations.flatten(0, 1),
        teams,
        decisions.flatten(0, 1),
        log_probabilities.flatten(),
        advice=advice.flatten(0, 1) if advice is not None else None,
    )
    rows = torch.arange((steps + 1) * batch).split(4096)
    values = torch.cat([policy.value(rollout.overview(some)) for some in rows])
    values = values.view(steps + 1, batch)
    advantage = advantages(rewards, values, over, config)
    rollout.advantages = advantage.flatten()
    rollout.returns = (advantage + values[:-1]).flatten()
    return rollout


def update(
    policy: Policy,
    optimiser: torch.optim.Optimizer,
    rollout: Rollout,
    config: PPOConfig,
    lesson: float = 0.0,
) -> dict[str, float]:
    """Improve the policy on one rollout. Returns averages worth watching.

    `lesson` is the weight of the teacher's advice next to the agent's own experience.
    """
    size = len(rollout.decisions)
    totals: dict[str, float] = {}
    count = 0
    for _ in range(config.epochs):
        for rows in torch.randperm(size).split(config.minibatch):
            views = rollout.views.pick(rows)
            log_probability, entropy = policy.judge(views, rollout.decisions[rows])
            change = log_probability - rollout.log_probabilities[rows]
            ratio = change.exp()
            advantage = rollout.advantages[rows]
            advantage = (advantage - advantage.mean()) / (advantage.std() + 1e-8)
            clipped = ratio.clamp(1 - config.clip, 1 + config.clip)
            policy_loss = -torch.minimum(ratio * advantage, clipped * advantage).mean()
            values = policy.value(rollout.overview(rows))
            value_loss = (values - rollout.returns[rows]).square().mean()
            loss = policy_loss + 0.5 * value_loss - config.entropy * entropy.mean()
            if rollout.advice is not None:
                advised, _ = policy.judge(views, rollout.advice[rows])
                loss = loss - lesson * advised.mean()

            optimiser.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(policy.actor.parameters(), config.max_gradient)
            torch.nn.utils.clip_grad_norm_(policy.critic.parameters(), config.max_gradient)
            optimiser.step()

            with torch.no_grad():
                watched = {
                    "policy_loss": policy_loss,
                    "value_loss": value_loss,
                    "entropy": entropy.mean(),
                    "kl": (ratio - 1 - change).mean(),
                    "clipped": (ratio != clipped).float().mean(),
                }
            for name, number in watched.items():
                totals[name] = totals.get(name, 0.0) + number.item()
            count += 1
    # An advantage is what the critic did not expect: 1 is a perfect critic, 0 a useless one.
    explained = 1 - rollout.advantages.var() / (rollout.returns.var() + 1e-8)
    return {name: total / count for name, total in totals.items()} | {
        "value_explained": explained.item()
    }
