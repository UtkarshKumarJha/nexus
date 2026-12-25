"""The rules that only matter when a team has more than one hero."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import torch

from agents.arena import play_match
from agents.scripted import hunter, idle, pusher, random
from environment.observation import feature_names
from simulation import COMMAND, Kind, MatchConfig, Outcome, new_match, step
from simulation.config import MAPS
from simulation.replay import Player, Recorder
from tests.helpers import attack, order, place
from tests.test_match import assert_exact_mirror
from training.evaluate import evaluate
from training.lane import Lane
from training.ppo import PPOConfig, collect
from training.run import RunConfig, make_lane, train
from training.telemetry import STATS, record
from training.vector import Matches
from training.vector import Player as Seat

PAIRS = MatchConfig(heroes_per_team=2)
QUIET = MatchConfig(heroes_per_team=2, waves_at_once=0)
BLUE_A, RED_A, BLUE_B, RED_B = range(4)


@pytest.mark.parametrize("size", [1, 2, 5])
def test_heroes_come_first_and_stand_apart(size: int) -> None:
    units = new_match(MatchConfig(heroes_per_team=size), seed=3).entities
    buildings = np.isin(units["kind"], (Kind.TOWER, Kind.BASE))
    assert units["hp"][buildings].tolist() == [1000.0 * size] * 2 + [1500.0 * size] * 2
    heroes = units[: 2 * size]
    assert (heroes["kind"] == Kind.HERO).all()
    assert (units["kind"][2 * size :] != Kind.HERO).all()
    assert (units["team"] == np.arange(len(units)) % 2).all()
    assert_exact_mirror(units)
    blue = np.sort(heroes["y"][::2])
    assert (np.diff(blue) >= 2 * heroes["radius"][0]).all()


@pytest.mark.parametrize("size", [0, 9])
def test_team_sizes_that_cannot_work_are_refused(size: int) -> None:
    with pytest.raises(ValueError, match=r"heroes_per_team|half_width"):
        MatchConfig(heroes_per_team=size)


@pytest.mark.parametrize("seed", range(2))
def test_neither_team_has_an_advantage(seed: int) -> None:
    lane, rng = new_match(PAIRS, seed), np.random.default_rng(seed)
    commands = np.zeros(4, COMMAND)
    while lane.outcome is Outcome.ONGOING:
        for slot in (BLUE_A, BLUE_B):
            x, y = rng.uniform(-1.0, 1.5), rng.uniform(-1.5, 1.5)
            action, target = int(rng.integers(4)), int(rng.integers(len(lane.entities)))
            commands[slot] = (x, y, x, y, action, target)
            commands[slot + 1] = (-x, -y, -x, -y, action, target ^ 1)
        step(lane, commands)
        assert_exact_mirror(lane.entities)
    assert lane.entities["deaths"].sum() > 0


def test_allies_share_experience_and_cannot_hurt_each_other() -> None:
    match = new_match(QUIET, seed=0)
    units = match.entities
    place(match, BLUE_A, -2.0, 0.0)
    place(match, BLUE_B, -2.0, 2.0)
    place(match, RED_A, 1.0, 0.0)
    units["hp"][RED_A] = 1.0
    stay = order()
    step(match, np.array([order(action=1, target=RED_A), stay, stay, stay], COMMAND))  # type: ignore[arg-type]
    assert units["experience"][[BLUE_A, BLUE_B]].tolist() == [50.0, 50.0]
    assert units["kills"][[BLUE_A, BLUE_B]].tolist() == [1, 0]
    lance = order(action=2, aim=(0.0, 1.0))  # type: ignore[arg-type]
    for _ in range(12):
        step(match, np.array([lance, stay, order(action=1, target=BLUE_A), stay], COMMAND))  # type: ignore[arg-type]
    assert units["hp"][BLUE_A] == units["max_hp"][BLUE_A]
    assert units["hp"][BLUE_B] == units["max_hp"][BLUE_B]


def test_every_hero_sees_its_allies_and_all_enemies() -> None:
    names = [feature_names(new_match(PAIRS, 0).entities, slot) for slot in range(4)]
    assert len({len(each) for each in names}) == 1
    assert {"ally.hero_1.hp", "enemy.hero_0.hp", "enemy.hero_1.lance_dx"} <= set(names[BLUE_A])
    assert "ally.hero_0.hp" in names[BLUE_B]


def test_a_team_match_can_be_recorded_and_played_again() -> None:
    match, recorder = new_match(PAIRS, 5), Recorder(("random",) * 4, 5, PAIRS)
    commands = np.zeros(4, COMMAND)
    for _ in range(400):
        for slot in range(4):
            random(match.entities, match.rules, match.tick, slot, 5, commands[slot])
        step(match, commands)
        recorder.add(match, commands)
    again = Player(recorder.replay())
    for _ in range(400):
        again.tick()
    assert (again.match.entities == match.entities).all()


def test_bots_can_play_as_teams() -> None:
    assert play_match(pusher, idle, 0, PAIRS).outcome is Outcome.BLUE_WIN
    assert play_match(idle, pusher, 0, PAIRS).outcome is Outcome.RED_WIN
    assert play_match(hunter, random, 0, PAIRS).outcome is Outcome.BLUE_WIN


def test_an_agent_refuses_a_game_it_was_not_trained_for() -> None:
    policy = Lane(Matches([(Seat.LEARNER, Seat.IDLE)], 0, PAIRS)).new_policy(hidden=8)
    with pytest.raises(ValueError, match="another map, team size or version"):
        evaluate(policy.player(), Seat.IDLE, matches=2)


def test_whoever_follows_the_advice_plays_like_the_pusher() -> None:
    game = replace(MAPS["three-lanes"](3), jungle=0)
    lane = Lane(Matches([(Seat.LEARNER, Seat.RANDOM), (Seat.RANDOM, Seat.LEARNER)] * 2, 5, game))
    while sum(lane.results.values()) < 3 * 4:
        lane.step(lane.advice())
    assert set(lane.results) == {(Seat.RANDOM, "win")}


def test_beginners_can_train_with_weaker_buildings() -> None:
    units = make_lane(RunConfig(0, heroes=3, buildings=0.5, matches=2)).matches.entities[0]
    assert units["max_hp"][units["kind"] == Kind.TOWER].tolist() == [1500.0] * 2
    assert units["max_hp"][units["kind"] == Kind.BASE].tolist() == [2250.0] * 2


def test_evaluation_counts_whole_teams() -> None:
    report = evaluate(Seat.PUSHER, Seat.IDLE, matches=4, game=PAIRS)
    assert report["win"] == report["win_as_red"] == 1.0
    assert report["minutes"] < 5.0


def test_the_critic_sees_the_whole_team_with_the_own_view_first() -> None:
    lane = Lane(Matches([(Seat.LEARNER, Seat.IDLE), (Seat.IDLE, Seat.LEARNER)], 0, PAIRS))
    seen, config = lane.matches.observations.copy(), PPOConfig(steps=1)
    rollout = collect(lane.new_policy(hidden=8), lane, config)
    overview = rollout.overview(torch.arange(4)).numpy()
    expected = [(0, BLUE_A, BLUE_B), (0, BLUE_B, BLUE_A), (1, RED_A, RED_B), (1, RED_B, RED_A)]
    for row, (match, me, ally) in zip(overview, expected, strict=True):
        assert (row == np.concatenate((seen[match, me], seen[match, ally]))).all()


@pytest.mark.parametrize("map", MAPS)
def test_teams_can_be_trained_and_evaluated(tmp_path: Path, map: str) -> None:
    ppo = PPOConfig(steps=8, epochs=1)
    config = RunConfig(
        0, ("self", "past", "pusher"), 2, map, matches=6, updates=2, hidden=16, ppo=ppo
    )
    policy = train(tmp_path / "pairs", config)
    assert policy.sizes["team"] == 2
    short = replace(MAPS[map](2), time_limit=4.0)
    report = evaluate(policy.player(), Seat.IDLE, matches=2, game=short)
    assert report["draw"] + report["win"] + report["loss"] == 1.0


def test_kills_wardens_and_time_together_are_counted() -> None:
    match = new_match(replace(MAPS["three-lanes"](2), waves_at_once=0, fog=0), seed=0)
    units, stats = match.entities, np.zeros((4, len(STATS)))
    warden = int(np.flatnonzero(units["kind"] == Kind.WARDEN)[0])
    units["hp"][[RED_A, RED_B, warden]] = 1.0
    place(match, BLUE_A, 0.0, 0.0)
    place(match, RED_A, 4.0, 0.0)
    place(match, BLUE_B, 4.0, 5.0)  # close to the victim and to its teammate
    commands = np.zeros(4, COMMAND)

    def play(slot: int, target: int) -> None:
        commands[:] = np.zeros(4, COMMAND)
        commands[slot] = attack(target)
        units["attack_ready"][slot] = 0
        step(match, commands)
        record(units, commands, match.events, len(match.events), match.rules, stats)

    play(BLUE_A, RED_A)
    place(match, BLUE_B, 0.0, -18.0)
    place(match, RED_B, 4.0, 0.0)
    play(BLUE_A, RED_B)
    units["hp"][warden] = 1.0
    place(match, BLUE_A, float(units["x"][warden]) + 4.0, float(units["y"][warden]))
    play(BLUE_A, warden)
    counted = dict(zip(STATS, stats[BLUE_A].tolist(), strict=True))
    assert (counted["kills"], counted["kills_together"], counted["wardens"]) == (2.0, 1.0, 1.0)
    assert counted["together_ticks"] == 1.0
