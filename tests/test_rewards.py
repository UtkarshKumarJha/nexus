import numpy as np
import pytest

from agents.scripted import Bot, pusher, random
from environment.rewards import HINTS, PARTS, WEIGHTS, reward, standing
from simulation import (
    COMMAND,
    DECISION_TICKS,
    MatchConfig,
    MatchState,
    Outcome,
    Team,
    new_match,
    step,
)
from tests.helpers import BLUE_BASE, RED_BASE, RED_HERO, RED_TOWER

DISCOUNT = 0.995


def score(state: MatchState, team: Team = Team.BLUE) -> dict[str, float]:
    out = np.zeros(len(HINTS))
    standing(state.entities, team, out)
    return dict(zip(HINTS, out.tolist(), strict=True))


def test_an_even_match_scores_zero(match: MatchState) -> None:
    assert set(score(match).values()) == {0.0}


@pytest.mark.parametrize(
    ("slot", "hint", "expected"),
    [
        (RED_BASE, "base", 0.15),
        (BLUE_BASE, "base", -0.15),
        (RED_TOWER, "tower", 0.10),
        (RED_HERO, "hero_hp", 0.025),
    ],
)
def test_each_hint_reacts_only_to_its_own_unit(
    match: MatchState, slot: int, hint: str, expected: float
) -> None:
    match.entities["hp"][slot] /= 2
    assert score(match) == pytest.approx(dict.fromkeys(HINTS, 0.0) | {hint: expected})


def test_deaths_count_each_time(match: MatchState) -> None:
    match.entities["deaths"][RED_HERO] = 3
    assert score(match)["deaths"] == pytest.approx(3 * WEIGHTS[3])
    assert score(match, Team.RED)["deaths"] == pytest.approx(-3 * WEIGHTS[3])


@pytest.mark.parametrize(
    ("outcome", "blue", "red"),
    [(Outcome.BLUE_WIN, 1, -1), (Outcome.RED_WIN, -1, 1), (Outcome.DRAW, 0, 0)],
)
def test_the_result_is_worth_one(outcome: Outcome, blue: float, red: float) -> None:
    out, nothing = np.zeros(len(PARTS)), np.zeros(len(HINTS))
    for team, expected in ((Team.BLUE, blue), (Team.RED, red)):
        reward(nothing, nothing, outcome, team, DISCOUNT, out)
        assert out[0] == expected


def rewards_of_a_match(blue: Bot, red: Bot, seed: int) -> tuple[Outcome, np.ndarray]:
    """Shape: decision, team, part."""
    state = new_match(MatchConfig(), seed)
    commands, rng, log = np.zeros(2, COMMAND), np.random.default_rng(seed), []
    before, after = np.zeros((2, len(HINTS))), np.zeros((2, len(HINTS)))
    while state.outcome is Outcome.ONGOING:
        for slot, bot in enumerate((blue, red)):
            bot(state.entities, state.rules, state.tick, slot, rng, commands[slot])
            standing(state.entities, slot, before[slot])
        for _ in range(DECISION_TICKS):
            if state.outcome is Outcome.ONGOING:
                step(state, commands)
        parts = np.zeros((2, len(PARTS)))
        for team in Team:
            standing(state.entities, team, after[team])
            reward(before[team], after[team], state.outcome, team, DISCOUNT, parts[team])
        log.append(parts)
    return state.outcome, np.array(log)


@pytest.mark.parametrize(("blue", "red"), [(pusher, random), (random, pusher), (random, random)])
def test_hints_cancel_out_over_a_match_and_leave_only_the_result(blue: Bot, red: Bot) -> None:
    outcome, parts = rewards_of_a_match(blue, red, seed=5)
    assert (parts.sum(axis=1) == 0.0).all()  # one team's reward is the other's loss
    assert np.abs(parts[:, :, 1:]).max() > 0.0

    discounts = DISCOUNT ** np.arange(len(parts))
    totals = (parts * discounts[:, None, None]).sum(axis=0)
    assert totals[:, 1:] == pytest.approx(0.0, abs=1e-12)
    result = {Outcome.BLUE_WIN: 1, Outcome.RED_WIN: -1, Outcome.DRAW: 0}[outcome]
    assert totals[0, 0] == pytest.approx(result * discounts[-1])
