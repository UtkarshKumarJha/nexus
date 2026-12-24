import pytest
import torch

from training.evaluate import evaluate, table, wilson
from training.lane import Lane
from training.vector import Matches, Player

torch.set_num_threads(1)


def test_the_confidence_interval_matches_known_values() -> None:
    assert wilson(100, 200) == pytest.approx((0.4314, 0.5686), abs=1e-4)
    assert wilson(0, 200) == pytest.approx((0.0, 0.0188), abs=1e-4)
    assert wilson(200, 200) == pytest.approx((0.9812, 1.0), abs=1e-4)


def test_a_known_result_is_reported_correctly() -> None:
    report = evaluate(Player.PUSHER, (Player.IDLE, Player.PUSHER), matches=6)
    against_idle, against_itself = report["idle"], report["pusher"]
    assert against_idle["win"] == against_idle["win_as_blue"] == against_idle["win_as_red"] == 1.0
    assert against_itself["draw"] == 1.0
    assert against_itself["minutes"] == 5.0
    assert against_itself["different_matches"] <= 2  # mirrored bots play one match, on two sides
    assert "win_as_red" in table(report)


def test_an_untrained_policy_loses_and_its_evaluation_can_be_repeated() -> None:
    torch.manual_seed(0)
    policy = Lane(Matches([(Player.LEARNER, Player.IDLE)], seed=0)).new_policy(hidden=16)
    first = evaluate(policy, (Player.PUSHER,), matches=6)
    assert first["pusher"]["loss"] == 1.0
    assert first["pusher"]["different_matches"] == 6
    assert first == evaluate(policy, (Player.PUSHER,), matches=6)
