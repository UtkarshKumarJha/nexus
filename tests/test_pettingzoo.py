import warnings
from typing import Any

import numpy as np
import pytest
from pettingzoo.test import parallel_api_test, parallel_seed_test

from environment.parallel import NexusLane
from environment.rewards import PARTS
from simulation import MatchConfig, Outcome

SHORT = MatchConfig(time_limit=20.0)


def play(env: NexusLane, seed: int, face_to_face: bool = False) -> list[tuple[Any, ...]]:
    """A whole match with masked random choices."""
    observations, _ = env.reset(seed=seed)
    if face_to_face:  # random walkers rarely meet by themselves
        env.match.entities["x"][:2] = -2.0, 2.0
    for i, agent in enumerate(env.agents):  # equal seeds would play an exact mirror match
        env.action_space(agent).seed(2 * seed + i)
    log = []
    while env.agents:
        actions = {
            a: env.action_space(a).sample(mask=observations[a]["action_mask"]) for a in env.agents
        }
        log.append(env.step(actions))
        observations = log[-1][0]
    return log


def test_pettingzoo_accepts_the_environment() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        parallel_api_test(NexusLane(SHORT), num_cycles=250)  # past the end of a match
        parallel_seed_test(lambda: NexusLane(SHORT), num_cycles=120)
        parallel_api_test(
            NexusLane(MatchConfig(time_limit=20.0, heroes_per_team=2)), num_cycles=120
        )


def test_observations_always_fit_their_space() -> None:
    env = NexusLane(SHORT)
    for observations, *_ in play(env, seed=1):
        for agent, view in observations.items():
            assert env.observation_space(agent).contains(view)


def test_a_timeout_is_a_real_ending() -> None:
    env = NexusLane(SHORT)
    log = play(env, seed=2)
    assert len(log) == 100  # 20 seconds at 5 decisions per second
    _, _, terminated, truncated, _ = log[-1]
    assert env.match.outcome is Outcome.DRAW
    assert terminated == {"blue": True, "red": True}
    assert truncated == {"blue": False, "red": False}
    with pytest.raises(RuntimeError, match="reset"):
        env.step({})


def test_rewards_are_the_sum_of_the_reported_parts_and_oppose_each_other() -> None:
    total = 0.0
    for _, rewards, _, _, infos in play(NexusLane(SHORT), seed=3, face_to_face=True):
        assert rewards["blue"] == -rewards["red"]
        assert set(infos["blue"]) == set(PARTS)
        assert rewards["blue"] == pytest.approx(sum(infos["blue"].values()))
        total += abs(rewards["blue"])
    assert total > 0.0


def test_matches_after_the_first_are_different_but_follow_from_the_seed() -> None:
    def starts(env: NexusLane) -> list[bytes]:
        first, _ = env.reset(seed=4)
        second, _ = env.reset()
        return [view["blue"]["observation"].tobytes() for view in (first, second)]

    one, two = starts(NexusLane()), starts(NexusLane())
    assert one == two
    assert one[0] != one[1]


@pytest.mark.parametrize("bad", [[9, 0, 0], [0, 4, 0], [0, 0, 8], [-1, 0, 0], [0, 0], None])
def test_choices_outside_the_action_space_are_refused(bad: Any) -> None:
    env = NexusLane()
    env.reset(seed=0)
    stay = np.zeros(3, np.int64)
    with pytest.raises((ValueError, TypeError)):
        env.step({"blue": bad, "red": stay})
