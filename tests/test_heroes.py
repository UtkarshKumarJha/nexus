"""Bastion and Willow: what their abilities do, and that agents can use them."""

from dataclasses import replace

import numpy as np
import pytest

from environment.observation import feature_names, observation
from environment.seat import Seat
from simulation import COMMAND, Action, EventKind, MatchConfig, MatchState, new_match, step
from simulation.config import MAPS, three_lanes
from simulation.contracts import Hero
from tests.helpers import Order, attack, order, place

CONFIG = replace(three_lanes(3), waves_at_once=0, passives=0)
KESTREL, RED_KESTREL, BASTION, RED_BASTION, WILLOW, RED_WILLOW = range(6)
FIRST = order(action=Action.ABILITY_1)
SECOND = order(action=Action.ABILITY_2)


@pytest.fixture
def match() -> MatchState:
    """Everyone far apart in the empty middle of the map."""
    match = new_match(CONFIG, seed=0)
    for slot in range(6):
        place(match, slot, (slot // 2 * 9.0 - 9.0), 18.0 if slot % 2 else -18.0)
    return match


def play(match: MatchState, ticks: int, given: dict[int, Order]) -> None:
    commands = np.array([given.get(slot, order()) for slot in range(6)], COMMAND)
    for _ in range(ticks):
        step(match, commands)


def test_red_can_have_other_heroes() -> None:
    match = new_match(MatchConfig(roster=("kestrel",), red_roster=("bastion",)), 0)
    heroes = match.entities[:2]
    assert heroes["hero"].tolist() == [Hero.KESTREL, Hero.BASTION]
    assert heroes["max_hp"].tolist() == [match.config.hero.max_hp, match.config.bastion.max_hp]
    assert match.config.lineup() == ("kestrel",)


def test_the_roster_decides_who_plays_and_both_teams_get_the_same(match: MatchState) -> None:
    units = match.entities
    assert units["hero"][:6].tolist() == [0, 0, 1, 1, 2, 2]
    assert units["max_hp"][[KESTREL, BASTION, WILLOW]].tolist() == [600.0, 850.0, 620.0]
    with pytest.raises(ValueError, match="roster"):
        MatchConfig(roster=("dragon",))
    with pytest.raises(ValueError, match="roster"):
        MatchConfig(roster=())


def test_the_lane_is_a_duel_of_kestrels_and_gives_teams_a_bastion() -> None:
    assert MAPS["lane"](1).lineup() == MatchConfig().lineup() == ("kestrel",)
    assert MAPS["lane"](2).lineup() == ("kestrel", "bastion")


def test_quake_hurts_and_stuns_everyone_near_from_the_next_tick(match: MatchState) -> None:
    units = match.entities
    place(match, BASTION, 0.0, 0.0)
    place(match, RED_KESTREL, 3.0, 0.0)
    place(match, RED_WILLOW, 0.0, 6.0)
    walk = order(move=(1.0, 0.0))
    play(match, 1, {BASTION: FIRST, RED_KESTREL: walk})
    assert units["hp"][[RED_KESTREL, RED_WILLOW]].tolist() == [510.0, 620.0]
    x = units["x"][RED_KESTREL]
    assert x > 3.0  # both acted at once, so it still walked in this tick
    play(match, 15, {RED_KESTREL: attack(BASTION)})  # 0.75 s
    assert units["hp"][BASTION] == 850.0
    play(match, 1, {RED_KESTREL: attack(BASTION)})
    assert units["hp"][BASTION] == 850.0 - 50.0


def test_a_stun_stops_a_dash_and_quakes_at_the_same_time_hit_both(match: MatchState) -> None:
    units = match.entities
    place(match, BASTION, 0.0, 0.0)
    place(match, RED_BASTION, 2.0, 0.0)
    place(match, RED_KESTREL, 1.0, 2.0)
    dash = order(action=Action.ABILITY_2, aim=(1.0, 0.0))
    play(match, 1, {BASTION: FIRST, RED_BASTION: FIRST, RED_KESTREL: dash})
    assert units["hp"][[BASTION, RED_BASTION]].tolist() == [760.0, 760.0]
    x = units["x"][RED_KESTREL]
    play(match, 5, {})
    assert units["x"][RED_KESTREL] == x


def test_bulwark_absorbs_damage_until_it_is_used_up_or_runs_out(match: MatchState) -> None:
    units = match.entities
    place(match, BASTION, 0.0, 0.0)
    place(match, RED_KESTREL, 4.0, 0.0)
    play(match, 1, {BASTION: SECOND})
    play(match, 1, {RED_KESTREL: attack(BASTION)})
    assert (units["hp"][BASTION], units["shield"][BASTION]) == (850.0, 130.0)
    units["attack_damage"][RED_KESTREL] = 200.0
    play(match, 20, {RED_KESTREL: attack(BASTION)})
    assert units["hp"][BASTION] == 850.0 - 70.0
    units["ability_2_ready"][BASTION], units["mana"][BASTION] = 0, 250.0
    play(match, 1, {BASTION: SECOND})
    play(match, 60, {})
    units["attack_ready"][RED_KESTREL] = 0
    before = units["hp"][BASTION]
    play(match, 1, {RED_KESTREL: attack(BASTION)})
    assert units["hp"][BASTION] == before - 200.0


def test_bulwark_also_shields_teammates_close_by_with_less(match: MatchState) -> None:
    units, rules = match.entities, match.config
    place(match, BASTION, 0.0, 0.0)
    place(match, KESTREL, 0.0, rules.bulwark_reach)
    place(match, WILLOW, 0.0, -rules.bulwark_reach - 2.0)
    place(match, RED_KESTREL, 4.0, 0.0)
    units["shield"][KESTREL], units["shield_until"][KESTREL] = 20.0, 100  # a weaker one is replaced
    play(match, 1, {BASTION: SECOND})
    full = rules.bulwark_shield
    assert units["shield"][[BASTION, KESTREL, WILLOW]].tolist() == [full, 0.6 * full, 0.0]
    assert units["shield"][RED_KESTREL] == 0.0
    assert units["shield_by"][KESTREL] == BASTION


def test_snare_roots_but_a_rooted_hero_can_still_attack(match: MatchState) -> None:
    units = match.entities
    place(match, WILLOW, 0.0, 0.0)
    place(match, RED_KESTREL, 4.0, 0.0)
    play(match, 1, {WILLOW: order(action=Action.ABILITY_1, aim=(1.0, 0.0))})
    while units["hp"][RED_KESTREL] == 600.0:
        play(match, 1, {})
    assert units["hp"][RED_KESTREL] == 515.0
    x = units["x"][RED_KESTREL]
    away = order(move=(1.0, 0.0), action=Action.ABILITY_2, aim=(1.0, 0.0))
    play(match, 24, {RED_KESTREL: away})
    assert units["x"][RED_KESTREL] == x
    assert units["ability_2_ready"][RED_KESTREL] == 0  # the dash was refused, not wasted
    play(match, 1, {RED_KESTREL: attack(WILLOW)})
    assert units["hp"][WILLOW] == 620.0 - 50.0
    play(match, 10, {RED_KESTREL: away})
    assert units["x"][RED_KESTREL] > x


def test_mend_heals_the_near_ally_in_most_need_but_never_beyond_full(match: MatchState) -> None:
    units = match.entities
    place(match, WILLOW, 0.0, 0.0)
    place(match, KESTREL, 3.0, 0.0)
    place(match, BASTION, 0.0, 3.0)
    units["hp"][[KESTREL, BASTION, WILLOW]] = 300.0, 800.0, 400.0
    units["mana"][WILLOW] = 350.0
    play(match, 1, {WILLOW: SECOND})
    assert units["hp"][[KESTREL, BASTION, WILLOW]].tolist() == [430.0, 800.0, 400.0]
    heals = match.events[match.events["kind"] == EventKind.HEAL]
    assert heals["target"].tolist() == [KESTREL]
    units["hp"][[KESTREL, WILLOW]] = 600.0, 515.0
    units["ability_2_ready"][WILLOW] = 0
    place(match, BASTION, 0.0, 9.0)  # too far
    play(match, 1, {WILLOW: SECOND})
    assert units["hp"][[KESTREL, BASTION, WILLOW]].tolist() == [600.0, 800.0, 620.0]


def test_agents_know_who_everyone_is_and_what_holds_them(match: MatchState) -> None:
    place(match, BASTION, 0.0, 0.0)
    place(match, RED_KESTREL, 2.0, 0.0)
    play(match, 1, {BASTION: FIRST})
    values = observation(match.entities, match.projectiles, match.rules, match.tick, BASTION)
    view = dict(zip(feature_names(match.entities, BASTION), values.tolist(), strict=True))
    assert view["self.bastion"] == view["ally.hero_2.willow"] == view["enemy.hero_0.kestrel"] == 1
    assert view["enemy.hero_0.held"] > 0.5
    assert view["enemy.hero_2.willow"] == view["enemy.hero_2.hidden"] == 1.0
    assert view["self.lance_wait"] > 0.95


@pytest.mark.parametrize(("slot", "hero"), [(KESTREL, 0), (BASTION, 1), (WILLOW, 2)])
def test_every_allowed_ability_really_happens(match: MatchState, slot: int, hero: int) -> None:
    units, seat = match.entities, Seat(match, slot)
    assert units["hero"][slot] == Hero(hero)
    place(match, slot, 0.0, 0.0)
    assert not seat.look(match).actions[Action.ABILITY_1]  # nobody is near
    place(match, RED_KESTREL, 2.0, 1.0)
    for action in (Action.ABILITY_1, Action.ABILITY_2):
        view, commands = seat.look(match), np.zeros(6, COMMAND)
        assert view.actions[action]
        target = int(np.flatnonzero(view.targets[action])[0])
        seat.order(match, (1, action, target), commands[slot])
        step(match, commands)
        casts = match.events[match.events["kind"] == EventKind.CAST]
        assert casts["amount"].tolist() == [action]
        assert not seat.look(match).actions[action]


def test_passives_change_damage_and_recovery_as_described() -> None:
    match = new_match(replace(CONFIG, passives=1), seed=0)
    units = match.entities
    for slot in range(6):
        place(match, slot, (slot // 2 * 9.0 - 9.0), 18.0 if slot % 2 else -18.0)

    place(match, KESTREL, 0.0, 0.0)
    place(match, RED_KESTREL, 4.0, 0.0)
    units["hp"][RED_KESTREL] = 239.0  # below 40%
    play(match, 1, {KESTREL: attack(RED_KESTREL), RED_KESTREL: attack(KESTREL)})
    assert units["hp"][RED_KESTREL] == 239.0 - 50.0 * 1.25
    assert units["hp"][KESTREL] == 600.0 - 50.0

    place(match, RED_BASTION, 0.0, 4.0)
    units["hp"][RED_BASTION], units["attack_ready"][KESTREL] = 340.0, 0  # exactly 40%: not yet
    play(match, 1, {KESTREL: attack(RED_BASTION)})
    assert units["hp"][RED_BASTION] == 340.0 - 50.0
    units["attack_ready"][KESTREL] = 0
    play(match, 1, {KESTREL: attack(RED_BASTION)})
    assert units["hp"][RED_BASTION] == 290.0 - 50.0 * 1.25 * 0.75

    units["hp"][[KESTREL, RED_KESTREL, WILLOW]] = 300.0
    place(match, WILLOW, 0.0, -5.0)
    play(match, 20, {})
    assert units["hp"][[KESTREL, RED_KESTREL, WILLOW]] == pytest.approx([306.0, 300.0, 306.2])
