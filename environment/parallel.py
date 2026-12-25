"""The 1v1 lane as a PettingZoo environment: one match, two agents who act at the same time.

This is the public face of the environment. Training runs many matches at once on the same compiled
functions and does not go through here (docs/DECISIONS.md D-011).
"""

from typing import Any

import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

from environment.actions import MOVES
from environment.observation import LIMIT
from environment.rewards import HINTS, PARTS, reward, standing
from environment.seat import Seat
from simulation import (
    COMMAND,
    DECISION_TICKS,
    Action,
    MatchConfig,
    Outcome,
    Team,
    new_match,
    step,
)

type Observation = dict[str, Any]


class NexusLane(ParallelEnv):  # type: ignore[misc] # PettingZoo ships no types
    """Every hero is an agent and decides 5 times per second until a base falls or time runs out.

    Agents are called `blue` and `red`, or `blue_0`, `red_0`, `blue_1` and so on in larger teams.
    Teammates always get the same reward.

    An action is `[direction, action, target]`. An observation holds `observation`, `action_mask`
    in the form that `action_space.sample` takes, and `target_mask` with the possible targets for
    each action. The time limit is a rule of the game, so a timeout terminates and never truncates.
    """

    metadata = {"name": "nexus_lane_v0", "render_modes": []}  # noqa: RUF012 - set by PettingZoo

    def __init__(self, config: MatchConfig | None = None, discount: float = 0.995) -> None:
        self.config = config or MatchConfig()
        self.discount = discount  # must equal the learner's, or the hints no longer cancel out
        teams = [team.name.lower() for team in Team]
        size = self.config.heroes_per_team
        self.possible_agents = (
            teams if size == 1 else [f"{team}_{i}" for i in range(size) for team in teams]
        )
        self.agents: list[str] = []
        self.match = new_match(self.config, seed=0)
        self._seeds = np.random.default_rng()

        self._seats = [Seat(self.match, slot) for slot in range(len(self.possible_agents))]
        choices = [len(MOVES), len(Action), len(self._seats[0].enemies)]
        self.action_spaces = {a: spaces.MultiDiscrete(choices) for a in self.possible_agents}
        self.observation_spaces = {
            agent: spaces.Dict(
                {
                    "observation": spaces.Box(-LIMIT, LIMIT, (self._seats[0].features,)),
                    "action_mask": spaces.Tuple([spaces.MultiBinary(n) for n in choices]),
                    "target_mask": spaces.MultiBinary([len(Action), choices[2]]),
                }
            )
            for agent in self.possible_agents
        }

    def observation_space(self, agent: str) -> spaces.Space[Any]:
        return self.observation_spaces[agent]

    def action_space(self, agent: str) -> spaces.Space[Any]:
        return self.action_spaces[agent]

    def reset(
        self, seed: int | None = None, options: dict[str, Any] | None = None
    ) -> tuple[dict[str, Observation], dict[str, dict[str, Any]]]:
        """Start a new match. A seed decides this match and every one after it."""
        if seed is not None:
            self._seeds = np.random.default_rng(seed)
        self.match = new_match(self.config, int(self._seeds.integers(2**63)))
        self.agents = self.possible_agents[:]
        return {agent: self._look(agent) for agent in self.agents}, {a: {} for a in self.agents}

    def step(
        self, actions: dict[str, Any]
    ) -> tuple[
        dict[str, Observation],
        dict[str, float],
        dict[str, bool],
        dict[str, bool],
        dict[str, dict[str, Any]],
    ]:
        """Both agents' decisions take effect together and are held for DECISION_TICKS."""
        match, agents = self.match, self.agents
        if not agents:
            raise RuntimeError("the match is over: call reset first")
        commands = np.zeros(len(agents), COMMAND)
        before, after = np.zeros((2, len(agents), len(HINTS)))
        for slot, agent in enumerate(agents):
            standing(match.entities, match.rules, slot, before[slot])
            choice = np.asarray(actions[agent], np.int64)
            if not self.action_spaces[agent].contains(choice):
                raise ValueError(f"{agent}: {actions[agent]} is not in {self.action_spaces[agent]}")
            self._seats[slot].order(match, choice.tolist(), commands[slot])
        for _ in range(DECISION_TICKS):
            step(match, commands)
            if match.outcome is not Outcome.ONGOING:
                break

        parts = np.zeros((len(agents), len(PARTS)))
        for slot, seat in enumerate(self._seats):
            standing(match.entities, match.rules, slot, after[slot])
            result = match.outcome, seat.team, self.discount
            reward(before[slot], after[slot], *result, parts[slot])
        gains = dict(zip(agents, parts, strict=True))
        over = match.outcome is not Outcome.ONGOING
        self.agents = [] if over else agents
        return (
            {agent: self._look(agent) for agent in agents},
            {agent: float(gain.sum()) for agent, gain in gains.items()},
            dict.fromkeys(agents, over),
            dict.fromkeys(agents, False),
            {a: dict(zip(PARTS, gain.tolist(), strict=True)) for a, gain in gains.items()},
        )

    def _look(self, agent: str) -> Observation:
        seat = self._seats[self.possible_agents.index(agent)]
        seen, moves, actions, targets = seat.look(self.match)
        any_target = targets[actions].any(axis=0)
        return {
            "observation": seen,
            "action_mask": tuple(mask.astype(np.int8) for mask in (moves, actions, any_target)),
            "target_mask": targets.astype(np.int8),
        }
