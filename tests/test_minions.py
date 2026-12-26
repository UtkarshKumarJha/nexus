import numpy as np
import pytest

from simulation import TICKS_PER_SECOND, EventKind, Kind, MatchConfig, MatchState, new_match
from tests.helpers import BLUE_HERO, RED_HERO, RED_TOWER, Records, place, play

FIRST = 6  # slots below this are heroes and buildings


def alive(state: MatchState, team: int) -> Records:
    units = state.entities[FIRST:]
    return units[(units["team"] == team) & (units["hp"] > 0)]


def seconds(value: float) -> int:
    return round(value * TICKS_PER_SECOND)


def test_waves_appear_on_schedule(lane: MatchState) -> None:
    play(lane, 1)
    for team in (0, 1):
        wave = alive(lane, team)
        assert len(wave) == 4
        assert (wave["attack_range"] > 1).sum() == 1
    played = play(lane, seconds(30) - 1)
    assert (alive(lane, 0)["spawned_at"] == 0).all()
    assert played
    play(lane, 1)
    assert (lane.entities["spawned_at"][FIRST:] == seconds(30)).sum() == 8


def test_a_wave_opens_for_its_tower_and_then_marches_three_in_front_and_one_behind(
    lane: MatchState,
) -> None:
    place(lane, BLUE_HERO, -29.0, 7.0)
    place(lane, RED_HERO, 29.0, -7.0)
    for ticks, spread in ((40, 2.7), (80, 1.25)):  # beside the own tower, and before the bridge
        play(lane, ticks)
        for team, forward in ((0, 1.0), (1, -1.0)):
            wave = alive(lane, team)
            swords, mage = wave[wave["attack_range"] < 1], wave[wave["attack_range"] > 1][0]
            assert np.ptp(swords["x"]) < 0.01  # in a straight row
            assert np.abs(swords["y"]).max() == pytest.approx(spread, abs=0.05)
            assert (swords["x"][0] - mage["x"]) * forward == pytest.approx(1.6, abs=0.1)
    assert abs(mage["y"]) < 0.3
    assert np.sort(np.abs(swords["y"]))[0] < 0.3


def test_opposing_waves_meet_and_fight_in_the_middle(lane: MatchState) -> None:
    place(lane, BLUE_HERO, -29.0, 7.0)
    place(lane, RED_HERO, 29.0, -7.0)
    play(lane, seconds(12))
    for team in (0, 1):
        wave = alive(lane, team)
        assert (np.abs(wave["x"]) < 4.0).all()
        assert (wave["hp"] < wave["max_hp"]).any()


def test_an_unopposed_wave_walks_past_its_own_tower_and_attacks_the_enemy_tower() -> None:
    lane = new_match(MatchConfig(), seed=0)
    play(lane, 1)
    lane.entities["hp"][FIRST + 1 :: 2] = 0.0  # remove red's wave
    play(lane, seconds(14))  # the tower has started on them but not finished
    wave = alive(lane, 0)
    assert len(wave) > 0
    assert (wave["target"] == RED_TOWER).all()
    assert lane.entities["hp"][RED_TOWER] < lane.config.tower.max_hp


def test_minions_hurt_a_hero_who_stands_among_them(lane: MatchState) -> None:
    place(lane, BLUE_HERO, 0.0, 0.0)
    log = play(lane, seconds(10))
    hits = [e for events in log for e in events if e["kind"] == EventKind.DAMAGE]
    assert any(e["target"] == BLUE_HERO and e["source"] >= FIRST for e in hits)


def test_a_reused_slot_starts_fresh_and_a_full_lane_gets_no_more_minions() -> None:
    lane = new_match(MatchConfig(waves_at_once=1, wave_interval=1.0), seed=0)
    play(lane, seconds(1.5))
    slots = lane.entities[FIRST:]
    assert (slots["spawned_at"] == 0).all()  # no room for the second wave
    slot = lane.entities[FIRST]
    slot["hp"], slot["attack_ready"], slot["target"], slot["vx"] = 0.0, 999, 3, 9.0
    play(lane, seconds(0.5) + 1)
    assert (slot["hp"], slot["attack_ready"], slot["target"]) == (slot["max_hp"], 0, -1)
    assert slot["spawned_at"] == seconds(2)
    assert (slots["spawned_at"][1:] == 0).all()


def test_dead_minions_stay_where_they_fell_and_do_nothing(lane: MatchState) -> None:
    play(lane, 5)
    lane.entities["hp"][FIRST:] = 0.0
    before = lane.entities[["x", "y"]].copy()
    log = play(lane, seconds(5))
    assert (lane.entities[["x", "y"]] == before).all()
    assert sum(len(events) for events in log) == 0


def test_every_minion_slot_belongs_to_the_mirrored_team(lane: MatchState) -> None:
    slots = lane.entities[FIRST:]
    assert (slots["kind"] == Kind.MINION).all()
    assert len(slots) == 24
    assert slots["team"].tolist() == [0, 1] * 12
