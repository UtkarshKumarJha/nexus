import math

import numpy as np
import pytest
from numba import njit

from agents.arena import play_match
from agents.scripted import hunter, idle, pusher, random
from simulation import COMMAND, DECISION_TICKS, Kind, MatchConfig, Outcome, new_match, step
from tests.helpers import Records
from tests.test_match import assert_exact_mirror


def test_the_pusher_beats_the_idle_bot_from_either_side() -> None:
    for seed in range(50):
        blue, red = (pusher, idle) if seed % 2 == 0 else (idle, pusher)
        expected = Outcome.BLUE_WIN if seed % 2 == 0 else Outcome.RED_WIN
        assert play_match(blue, red, seed).outcome is expected, seed


def test_the_pusher_beats_the_random_bot() -> None:
    wins = sum(play_match(pusher, random, seed).outcome is Outcome.BLUE_WIN for seed in range(20))
    assert wins >= 19


def test_two_pushers_stay_exact_mirrors_to_the_end() -> None:
    state = new_match(MatchConfig(), seed=0)
    commands, seed = np.zeros(2, COMMAND), 0
    while state.outcome is Outcome.ONGOING:
        if state.tick % DECISION_TICKS == 0:
            for slot in range(2):
                pusher(state.entities, state.rules, state.tick, slot, seed, commands[slot])
        step(state, commands)
        assert_exact_mirror(state.entities)
    assert state.outcome is Outcome.DRAW


def test_the_same_seed_gives_the_same_match_with_random_bots() -> None:
    first, second = play_match(random, random, 3), play_match(random, random, 3)
    assert (first.entities == second.entities).all()
    assert (first.entities != play_match(random, random, 4).entities).any()


@njit
def broken_rule(units: Records, rules: np.void) -> int:
    """The number of the first broken rule, or 0. Compiled, because it runs on every tick."""
    for unit in units:
        for value in (unit["x"], unit["y"], unit["hp"], unit["mana"], unit["vx"], unit["vy"]):
            if not math.isfinite(value):
                return 1
        if not (0.0 <= unit["hp"] <= unit["max_hp"] and 0.0 <= unit["mana"] <= unit["max_mana"]):
            return 2
        if unit["hp"] <= 0.0 or unit["move_speed"] == 0.0:
            continue
        if (
            abs(unit["x"]) > rules["half_length"] - unit["radius"]
            or abs(unit["y"]) > rules["half_width"] - unit["radius"]
        ):
            return 3
        for building in units:
            if building["kind"] in (Kind.TOWER, Kind.BASE) and building["hp"] > 0.0:
                distance = math.hypot(unit["x"] - building["x"], unit["y"] - building["y"])
                if distance < unit["radius"] + building["radius"] - 1e-9:
                    return 4
    return 0


def play_and_check(seed: int) -> None:
    state = new_match(MatchConfig(), seed)
    commands = np.zeros(2, COMMAND)
    while state.outcome is Outcome.ONGOING:
        if state.tick % DECISION_TICKS == 0:
            for slot in range(2):
                random(state.entities, state.rules, state.tick, slot, seed, commands[slot])
        step(state, commands)
        assert broken_rule(state.entities, state.rules) == 0, (seed, state.tick)


def test_random_play_never_breaks_a_rule() -> None:
    for seed in range(10):
        play_and_check(seed)


@pytest.mark.slow
@pytest.mark.parametrize("part", range(4))
def test_random_play_never_breaks_a_rule_in_many_matches(part: int) -> None:
    for seed in range(10 + part, 210, 4):
        play_and_check(seed)


def test_the_hunter_is_a_different_kind_of_opponent() -> None:
    """It takes the first fight against the pusher, which never dies against itself."""
    for blue, red, prey in ((hunter, pusher, 1), (pusher, hunter, 0)):
        final = play_match(blue, red, seed=0)
        assert final.entities["deaths"][prey] >= 1
        assert final.entities["deaths"][1 - prey] == 0
    wins = sum(play_match(hunter, idle, seed).outcome is Outcome.BLUE_WIN for seed in range(10))
    assert wins >= 6
