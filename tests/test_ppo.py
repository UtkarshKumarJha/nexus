"""PPO is checked on a puzzle with a known best score before it plays NEXUS."""

import math

import pytest
import torch
from torch import Tensor

from agents.policy import Policy, Views
from training.ppo import PPOConfig, advantages, collect, update

MOVES, ACTIONS, TARGETS, ATTACK = 9, 4, 8, 1
torch.set_num_threads(1)  # batches this small only get slower with more


class Puzzle:
    """Do what the observation asks for. The reward for it only arrives one step later.

    Each step asks for a direction, and either for an attack on a given target or for no action.
    Getting both right is worth 1, so the best possible average reward is exactly 1.
    """

    def __init__(self, batch: int, length: int = 8) -> None:
        self.batch, self.length, self.time = batch, length, 0
        self.owed = torch.zeros(batch)
        self._ask()

    def _ask(self) -> None:
        self.move = torch.randint(MOVES, (self.batch,))
        self.target = torch.randint(TARGETS, (self.batch,))
        self.attack = torch.randint(2, (self.batch,))
        self.moves = torch.rand(self.batch, MOVES) > 0.3
        self.moves[torch.arange(self.batch), self.move] = True  # never forbid the right answer

    def views(self) -> Views:
        one_hot = torch.nn.functional.one_hot
        observations = torch.cat(
            (one_hot(self.move, MOVES), one_hot(self.target, TARGETS), self.attack[:, None]), dim=1
        ).float()
        actions = torch.ones(self.batch, ACTIONS, dtype=torch.bool)
        actions[:, 3] = False
        targets = torch.zeros(self.batch, ACTIONS, TARGETS, dtype=torch.bool)
        targets[:, :, 0] = True
        targets[:, ATTACK] = True
        return Views(observations, self.moves, actions, targets)

    def teams(self) -> Tensor:
        return torch.arange(self.batch)[:, None]

    def advice(self) -> Tensor:
        return torch.stack((self.move, self.attack, self.target * self.attack), dim=1)

    def step(self, decisions: Tensor) -> tuple[Tensor, Tensor]:
        move, action, target = decisions.unbind(1)
        assert self.moves[torch.arange(self.batch), move].all()
        assert (action != 3).all()
        right = (action == self.attack) & ((self.attack == 0) | (target == self.target))
        earned = 0.5 * (move == self.move) + 0.5 * right
        self.time += 1
        over = self.time % self.length == 0
        rewards = self.owed + (earned if over else 0.0)
        self.owed = torch.zeros(self.batch) if over else earned
        self._ask()
        return rewards, torch.full((self.batch,), over)


def test_ppo_solves_the_puzzle() -> None:
    torch.manual_seed(0)
    policy, puzzle = Policy(MOVES + TARGETS + 1, MOVES, ACTIONS, TARGETS, hidden=64), Puzzle(64)
    config = PPOConfig(steps=32, minibatch=512, learning_rate=1e-3, discount=0.9)
    optimiser = torch.optim.Adam(policy.parameters(), lr=config.learning_rate)

    def average_reward() -> float:
        with torch.no_grad():
            rewards = [puzzle.step(policy.act(puzzle.views())[0])[0].mean() for _ in range(64)]
        return torch.stack(rewards).mean().item()

    assert average_reward() < 0.35
    for _ in range(120):
        update(policy, optimiser, collect(policy, puzzle, config), config)
    assert average_reward() > 0.95


def test_lessons_teach_what_the_teacher_does() -> None:
    torch.manual_seed(0)
    puzzle, config = Puzzle(64), PPOConfig(steps=32, minibatch=256, learning_rate=3e-3)
    policy = Policy(MOVES + TARGETS + 1, MOVES, ACTIONS, TARGETS, hidden=32)
    optimiser = torch.optim.Adam(policy.parameters(), lr=config.learning_rate)
    for _ in range(20):
        update(policy, optimiser, collect(policy, puzzle, config, lesson=True), config, lesson=1.0)
    decisions, _ = policy.act(puzzle.views(), greedy=True)
    assert (decisions == puzzle.advice()).all(dim=1).float().mean() > 0.9


def test_advantages_match_their_definition() -> None:
    torch.manual_seed(1)
    config = PPOConfig(discount=0.9, trace=0.8)
    steps, batch = 12, 5
    rewards, values = torch.randn(steps, batch), torch.randn(steps + 1, batch)
    over = torch.rand(steps, batch) < 0.2
    result = advantages(rewards, values, over, config)
    for b in range(batch):
        for t in range(steps):
            expected, weight = 0.0, 1.0
            for k in range(t, steps):
                future = 0.0 if over[k, b] else 0.9 * values[k + 1, b].item()
                expected += weight * (rewards[k, b].item() + future - values[k, b].item())
                if over[k, b]:
                    break
                weight *= 0.9 * 0.8
            assert result[t, b].item() == pytest.approx(expected, abs=1e-5)


def views(batch: int) -> Views:
    moves, actions = torch.rand(batch, MOVES) > 0.5, torch.rand(batch, ACTIONS) > 0.5
    targets = torch.rand(batch, ACTIONS, TARGETS) > 0.5
    moves[:, 0] = actions[:, 0] = targets[:, :, 0] = True
    return Views(torch.randn(batch, 6), moves, actions, targets)


def test_forbidden_choices_are_never_made_and_probabilities_add_up() -> None:
    torch.manual_seed(2)
    policy = Policy(6, MOVES, ACTIONS, TARGETS, hidden=16)
    seen = views(4000)
    for greedy in (False, True):
        decisions, log_probability = policy.act(seen, greedy)
        rows, (move, action, target) = torch.arange(4000), decisions.unbind(1)
        assert seen.moves[rows, move].all()
        assert seen.actions[rows, action].all()
        assert seen.targets[rows, action, target].all()
        again, _ = policy.judge(seen, decisions)
        assert torch.allclose(again, log_probability)

    one = seen.pick(torch.zeros(MOVES * ACTIONS * TARGETS, dtype=torch.long))
    every = torch.cartesian_prod(torch.arange(MOVES), torch.arange(ACTIONS), torch.arange(TARGETS))
    log_probability, entropy = policy.judge(one, every)
    assert log_probability.exp().sum().item() == pytest.approx(1.0, abs=1e-5)
    possible = log_probability > -1e6
    by_hand = -(log_probability.exp() * log_probability)[possible].sum().item()
    assert entropy[0].item() == pytest.approx(by_hand, abs=1e-5)


def test_an_untrained_critic_expects_next_to_nothing() -> None:
    torch.manual_seed(4)
    policy = Policy(6, MOVES, ACTIONS, TARGETS)
    assert policy.critic(torch.randn(1000, 6)).abs().max().item() < 0.1


def test_sampling_follows_the_probabilities() -> None:
    torch.manual_seed(3)
    policy = Policy(6, MOVES, ACTIONS, TARGETS, hidden=16)
    with torch.no_grad():
        policy.actor[-1].get_parameter("bias")[0] = math.log(
            4.0
        )  # one direction four times as likely
    seen = views(1).pick(torch.zeros(20_000, dtype=torch.long))
    seen = seen._replace(moves=torch.ones_like(seen.moves))
    decisions, _ = policy.act(seen)
    assert (decisions[:, 0] == 0).float().mean().item() == pytest.approx(4 / 12, abs=0.02)
