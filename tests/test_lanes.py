"""The larger map: three lanes, a tower in each, and waves that follow them."""

from dataclasses import replace

import numpy as np
import pytest

from agents.arena import play_match
from agents.scripted import idle, pusher, random
from simulation import COMMAND, DECISION_TICKS, Kind, MatchConfig, Outcome, new_match, step
from simulation.combat import can_attack
from simulation.config import three_lanes
from tests.helpers import place
from tests.test_match import assert_exact_mirror

MAP = three_lanes(3)


def test_each_lane_has_a_tower_and_its_own_minions() -> None:
    match = new_match(MAP, seed=0)
    units = match.entities
    towers = units[units["kind"] == Kind.TOWER]
    assert sorted(zip(towers["x"].tolist(), towers["y"].tolist(), strict=True)) == sorted(
        (x, y) for x in (-20.0, 20.0) for y in (-14.0, 0.0, 14.0)
    )
    step(match, np.zeros(6, COMMAND))
    minions = units[(units["kind"] == Kind.MINION) & (units["hp"] > 0.0)]
    assert len(minions) == 2 * 3 * 4
    assert_exact_mirror(units)


def test_side_waves_leave_the_base_walk_their_lane_and_reach_the_other_base() -> None:
    match = new_match(replace(MAP, waves_at_once=1), seed=0)
    units = match.entities
    units["hp"][(units["kind"] == Kind.TOWER) & (units["team"] == 1)] = 0.0
    for hero in range(6):  # heroes would stop them
        place(match, hero, 39.0 * (hero % 2 * 2 - 1), 21.0)
    blue = np.flatnonzero((units["kind"] == Kind.MINION) & (units["team"] == 0))
    in_the_middle, near_the_base = set(), set()
    for _ in range(500):
        step(match, np.zeros(6, COMMAND))
        units["hp"][(units["kind"] == Kind.MINION) & (units["team"] == 1)] = 0.0  # nobody fights
        for slot in blue:
            if abs(units["x"][slot]) < 5.0:
                in_the_middle.add(round(units["y"][slot] / 14.0) * 14)
            if units["x"][slot] > 32.5:  # the base stops them there
                near_the_base.add(int(units["lane"][slot]))
                assert abs(units["y"][slot]) < 8.0
    assert in_the_middle == {-14, 0, 14}
    assert near_the_base == {-14, 0, 14}


def test_a_base_opens_when_any_of_its_towers_falls() -> None:
    match = new_match(MAP, seed=0)
    units = match.entities
    base = int(np.flatnonzero((units["kind"] == Kind.BASE) & (units["team"] == 1))[0])
    towers = np.flatnonzero((units["kind"] == Kind.TOWER) & (units["team"] == 1))
    place(match, 0, units["x"][base] - 4.0, 0.0)
    assert not can_attack(units, 0, base)
    units["hp"][towers[2]] = 0.0
    assert can_attack(units, 0, base)


def test_teams_are_exact_mirrors_on_the_larger_map() -> None:
    match = new_match(three_lanes(5), seed=1)
    commands = np.zeros(10, COMMAND)
    while match.outcome is Outcome.ONGOING:
        if match.tick % DECISION_TICKS == 0:
            for slot in range(10):
                pusher(match.entities, match.rules, match.tick, slot, 0, commands[slot])
        step(match, commands)
        assert_exact_mirror(match.entities)
    assert match.outcome is Outcome.DRAW


def test_five_against_five_can_be_won() -> None:
    assert play_match(pusher, idle, 0, three_lanes(5)).outcome is Outcome.BLUE_WIN
    assert play_match(random, pusher, 0, three_lanes(5)).outcome is Outcome.RED_WIN


def test_maps_that_cannot_work_are_refused() -> None:
    with pytest.raises(ValueError, match="1 or 3"):
        MatchConfig(lanes=2)
    with pytest.raises(ValueError, match="half_width"):
        MatchConfig(lanes=3)
