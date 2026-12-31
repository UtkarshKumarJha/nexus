import math

import numpy as np
import pytest
from numba import njit

from agents.arena import play_match
from agents.scripted import Bot, archer, hunter, idle, pusher, random
from simulation import COMMAND, DECISION_TICKS, Kind, MatchConfig, Outcome, new_match, step
from simulation.config import TEAM, three_lanes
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


@pytest.mark.parametrize("bot", [pusher, hunter, archer])
@pytest.mark.parametrize("config", [MatchConfig(), three_lanes(3)])
def test_bots_find_the_way_past_their_own_base_and_back(config: MatchConfig, bot: Bot) -> None:
    match, slots = new_match(config, seed=0), range(2 * config.heroes_per_team)
    commands, units = np.zeros(len(slots), COMMAND), match.entities
    units["x"][slots], units["y"][slots] = np.array([-1, 1] * config.heroes_per_team), 0.0
    units["x"][slots] *= config.hero_spawn_x  # exactly behind the base

    def walk(seconds: int) -> None:
        for _ in range(20 * seconds):
            for slot in slots:
                bot(units, match.rules, match.tick, slot, 0, commands[slot])
            step(match, commands)

    walk(5)
    assert (np.abs(units["x"][slots]) < config.base_x - config.base.radius).all()
    units["hp"][slots] = 10.0  # so little that a Mend does not send anyone back to fight
    units["self_heal_ready"][slots] = units["area_heal_ready"][slots] = 10_000
    walk(6)
    home = np.abs(np.abs(units["x"][slots]) - config.hero_spawn_x)
    assert (np.hypot(home, units["y"][slots]) <= config.fountain_radius).all()


def test_the_hunter_reaches_an_enemy_beyond_the_river() -> None:
    """Bastion must come close. At the bank it would be shot without an answer."""
    config = MatchConfig(roster=("bastion",), waves_at_once=0)
    match, commands = new_match(config, seed=0), np.zeros(2, COMMAND)
    units = match.entities
    units["x"][:2], units["y"][:2] = (-5.0, 5.0), 6.0
    for _ in range(100):
        hunter(units, match.rules, match.tick, 0, 0, commands[0])
        step(match, commands)
    assert units["hp"][1] < units["max_hp"][1]


def test_the_archer_shoots_while_it_steps_back() -> None:
    """The owner saw Kestrel let Bastion walk up to it. Bastion itself has to come close."""
    match = new_match(MatchConfig(heroes_per_team=2, roster=TEAM), seed=0)
    units, commands = match.entities, np.zeros(4, COMMAND)
    units["x"][:4], units["y"][:4] = (-2.0, 25.0, -25.0, 1.5), 0.0  # blue Kestrel, red Bastion
    units["ability_2_ready"][[0, 3]] = 10_000  # only steps and shots, no dash and no shield
    for _ in range(20):
        for slot in (0, 3):
            archer(units, match.rules, match.tick, slot, 0, commands[slot])
        step(match, commands)
    assert units["x"][0] < -2.3 and units["x"][3] < 0.5  # one goes back, the other comes after it
    assert units["hp"][3] < units["max_hp"][3]


def test_every_match_has_its_own_character() -> None:
    """Except with seed 0, two teams of the same bot do not mirror each other."""
    final = play_match(pusher, pusher, seed=1)
    blue, red = final.entities[0::2], final.entities[1::2]
    assert (blue["x"] != -red["x"]).any()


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
    """It hunts down the pusher, which never dies against itself."""
    for blue, red, prey in ((hunter, pusher, 1), (pusher, hunter, 0)):
        kills = [play_match(blue, red, seed).entities["kills"][1 - prey] for seed in range(1, 6)]
        assert sum(kills) >= 5
    assert play_match(pusher, pusher, seed=0).entities["kills"][:2].tolist() == [0, 0]
    wins = sum(play_match(hunter, idle, seed).outcome is Outcome.BLUE_WIN for seed in range(10))
    assert wins >= 6
