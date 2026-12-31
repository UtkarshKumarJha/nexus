from pathlib import Path

import numpy as np
import pytest
import torch

from agents.actor import Actor
from agents.checkpoints import find_checkpoint
from agents.policy import Policy
from environment.observation import observation
from simulation import new_match
from simulation.config import MAPS
from training.evaluate import blinded, contestant, evaluate, table, wilson
from training.ladder import ladder
from training.lane import Lane
from training.vector import Matches, Player

torch.set_num_threads(1)


def test_the_confidence_interval_matches_known_values() -> None:
    assert wilson(100, 200) == pytest.approx((0.4314, 0.5686), abs=1e-4)
    assert wilson(0, 200) == pytest.approx((0.0, 0.0188), abs=1e-4)
    assert wilson(200, 200) == pytest.approx((0.9812, 1.0), abs=1e-4)


def test_a_known_result_is_reported_correctly() -> None:
    against_idle = evaluate(Player.PUSHER, Player.IDLE, matches=6)
    against_itself = evaluate(Player.IDLE, Player.IDLE, matches=6)
    assert against_idle["win"] == against_idle["win_as_blue"] == against_idle["win_as_red"] == 1.0
    assert against_itself["draw"] == 1.0
    assert against_itself["minutes"] == 8.0
    assert "win_as_red" in table({"idle": against_idle})


def untrained(seed: int) -> Policy:
    torch.manual_seed(seed)
    return Lane(Matches([(Player.LEARNER, Player.IDLE)], seed=0)).new_policy(hidden=16)


def test_an_untrained_policy_loses_and_its_evaluation_can_be_repeated() -> None:
    policy = untrained(0).player()
    first = evaluate(policy, Player.PUSHER, matches=6)
    assert first["loss"] == 1.0
    assert first["different_matches"] == 6
    assert first == evaluate(policy, Player.PUSHER, matches=6)


def test_two_policies_can_meet_and_each_plays_its_own_seat() -> None:
    """The first always stays and the second always walks forward, so only the second arrives."""
    stays, walks = untrained(0), untrained(0)
    with torch.no_grad():
        for policy, move in ((stays, 0), (walks, 1)):
            policy.actor[-1].get_parameter("bias")[move] = 1e4
    assert evaluate(stays.player(), walks.player(), matches=4)["fountain_share"] > 0.8
    assert evaluate(walks.player(), stays.player(), matches=4)["fountain_share"] < 0.2


def test_a_blinded_agent_does_not_care_where_its_teammates_are() -> None:
    game = MAPS["three-lanes"](3)
    here, there = new_match(game, 0), new_match(game, 0)
    there.entities["x"][2] += 5.0  # a teammate of the first hero
    views = [
        np.stack([observation(m.entities, m.projectiles, m.rules, m.tick, 0)] * 200)
        for m in (here, there)
    ]
    torch.manual_seed(0)
    lane = Lane(Matches([(Player.LEARNER, Player.IDLE)], seed=0, config=game))
    agent = lane.new_policy(hidden=16).player()
    agent.weights[4][:] *= 300.0  # a beginner hardly prefers anything
    masks = [np.ones((200, *part.shape[1:]), np.bool_) for part in lane.views()[1:]]
    rows, luck = np.arange(200), np.random.default_rng(0).random((200, 3))

    def decided(player: Actor, seen: np.ndarray) -> np.ndarray:
        decisions = np.zeros((200, 3), np.int64)
        player.act([seen, *masks], rows, luck, decisions)
        return decisions

    assert (decided(agent, views[0]) != decided(agent, views[1])).any()
    blind = blinded(agent, game)
    assert (decided(blind, views[0]) == decided(blind, views[1])).all()


def test_the_ladder_shows_who_beats_whom() -> None:
    points = ladder([Player.IDLE, Player.PUSHER, Player.IDLE], matches=4)
    assert points.tolist() == [[0.5, 0.0, 0.5], [1.0, 0.5, 1.0], [0.5, 0.0, 0.5]]


def test_contestants_are_found_by_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agents.checkpoints.RUNS", tmp_path)
    for number in (0, 50, 100):
        torch.save({}, tmp_path / f"checkpoint_{number:06}.pt")
    assert contestant("pusher") is Player.PUSHER
    assert find_checkpoint(".").stem == "checkpoint_000100"
    assert find_checkpoint(".@50").stem == "checkpoint_000050"
    with pytest.raises(FileNotFoundError, match="no checkpoints"):
        contestant("nobody")
