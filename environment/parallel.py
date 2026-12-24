"""The 1v1 lane as a PettingZoo environment: one match, two agents who act at the same time.

This is the public face of the environment. Training runs many matches at once on the same compiled
functions and does not go through here (docs/DECISIONS.md D-011).
"""

from typing import Any

import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

from environment.actions import MOVES, find_masks, give_order
from environment.observation import LIMIT, feature_names, find_rows, observe, row_names
from environment.rewards import HINTS, PARTS, reward, standing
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
    """Agents `blue` and `red` decide 5 times per second until a base falls or time runs out.

    An action is `[direction, action, target]`. An observation holds `observation`, `action_mask`
    in the form that `action_space.sample` takes, and `target_mask` with the possible targets for
    each action. The time limit is a rule of the game, so a timeout terminates and never truncates.
    """

    metadata = {"name": "nexus_lane_v0", "render_modes": []}  # noqa: RUF012 - set by PettingZoo

    def __init__(self, config: MatchConfig | None = None, discount: float = 0.995) -> None:
        self.config = config or MatchConfig()
        self.discount = discount  # must equal the learner's, or the hints no longer cancel out
        self.possible_agents = [team.name.lower() for team in Team]
        self.agents: list[str] = []
        self.match = new_match(self.config, seed=0)
        self._seeds = np.random.default_rng()

        units = self.match.entities
        self._enemies = [np.zeros(len(row_names(units, t, 1 - t)), np.int64) for t in Team]
        self._allies = [np.zeros(len(row_names(units, t, t)), np.int64) for t in Team]
        choices = [len(MOVES), len(Action), len(self._enemies[0])]
        self._features = len(feature_names(units))
        self.action_spaces = {a: spaces.MultiDiscrete(choices) for a in self.possible_agents}
        self.observation_spaces = {
            agent: spaces.Dict(
                {
                    "observation": spaces.Box(-LIMIT, LIMIT, (self._features,)),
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
        commands = np.zeros(len(Team), COMMAND)
        before, after = np.zeros((2, len(HINTS))), np.zeros((2, len(HINTS)))
        for team, agent in enumerate(agents):
            choice = np.asarray(actions[agent], np.int64)
            if not self.action_spaces[agent].contains(choice):
                raise ValueError(f"{agent}: {actions[agent]} is not in {self.action_spaces[agent]}")
            find_rows(match.entities, team, 1 - team, self._enemies[team])
            give_order(match.entities, team, self._enemies[team], *choice, commands[team])
            standing(match.entities, team, before[team])
        for _ in range(DECISION_TICKS):
            step(match, commands)
            if match.outcome is not Outcome.ONGOING:
                break

        parts = np.zeros((2, len(PARTS)))
        for team in Team:
            standing(match.entities, team, after[team])
            reward(before[team], after[team], match.outcome, team, self.discount, parts[team])
        over = match.outcome is not Outcome.ONGOING
        self.agents = [] if over else agents
        return (
            {agent: self._look(agent) for agent in agents},
            {agent: float(parts[team].sum()) for team, agent in enumerate(agents)},
            dict.fromkeys(agents, over),
            dict.fromkeys(agents, False),
            {a: dict(zip(PARTS, parts[t].tolist(), strict=True)) for t, a in enumerate(agents)},
        )

    def _look(self, agent: str) -> Observation:
        match, team = self.match, self.possible_agents.index(agent)
        enemies, allies = self._enemies[team], self._allies[team]
        find_rows(match.entities, team, 1 - team, enemies)
        find_rows(match.entities, team, team, allies)
        seen = np.zeros(self._features, np.float32)
        observe(
            match.entities, match.projectiles, match.rules, match.tick, team, enemies, allies, seen
        )
        moves, actions = np.zeros(len(MOVES), np.bool_), np.zeros(len(Action), np.bool_)
        targets = np.zeros((len(Action), len(enemies)), np.bool_)
        find_masks(match.entities, match.rules, match.tick, team, enemies, moves, actions, targets)
        any_target = targets[actions].any(axis=0)
        return {
            "observation": seen,
            "action_mask": tuple(mask.astype(np.int8) for mask in (moves, actions, any_target)),
            "target_mask": targets.astype(np.int8),
        }
