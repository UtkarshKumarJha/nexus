from pathlib import Path

import pytest
import torch

from agents.checkpoints import find_checkpoint
from agents.policy import Policy
from training.evaluate import contestant, evaluate, table, wilson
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
    against_itself = evaluate(Player.PUSHER, Player.PUSHER, matches=6)
    assert against_idle["win"] == against_idle["win_as_blue"] == against_idle["win_as_red"] == 1.0
    assert against_itself["draw"] == 1.0
    assert against_itself["minutes"] == 5.0
    assert against_itself["different_matches"] <= 2  # mirrored bots play one match, on two sides
    assert "win_as_red" in table({"idle": against_idle})


def untrained(seed: int) -> Policy:
    torch.manual_seed(seed)
    return Lane(Matches([(Player.LEARNER, Player.IDLE)], seed=0)).new_policy(hidden=16)


def test_an_untrained_policy_loses_and_its_evaluation_can_be_repeated() -> None:
    policy = untrained(0)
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
    assert evaluate(stays, walks, matches=4)["fountain_share"] > 0.9
    assert evaluate(walks, stays, matches=4)["fountain_share"] < 0.2


def test_the_ladder_shows_who_beats_whom() -> None:
    points = ladder([Player.IDLE, Player.PUSHER, Player.PUSHER], matches=4)
    assert points.tolist() == [[0.5, 0.0, 0.0], [1.0, 0.5, 0.5], [1.0, 0.5, 0.5]]


def test_contestants_are_found_by_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("agents.checkpoints.RUNS", tmp_path)
    for number in (0, 50, 100):
        torch.save({}, tmp_path / f"checkpoint_{number:06}.pt")
    assert contestant("pusher") is Player.PUSHER
    assert find_checkpoint(".").stem == "checkpoint_000100"
    assert find_checkpoint(".@50").stem == "checkpoint_000050"
    with pytest.raises(FileNotFoundError, match="no checkpoints"):
        contestant("nobody")
