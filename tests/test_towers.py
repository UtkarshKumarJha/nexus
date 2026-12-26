import pytest

from simulation import MatchConfig, MatchState
from simulation.config import HEROES, three_lanes
from tests.helpers import (
    BLUE_HERO,
    RED_BASE,
    RED_HERO,
    RED_TOWER,
    Order,
    attack,
    lance,
    order,
    place,
    play,
)

BLUE_MINION = 6


@pytest.fixture
def siege(lane: MatchState) -> MatchState:
    """The blue hero and one sturdy blue minion under the red tower at x = 15."""
    play(lane, 1)
    lane.entities["hp"][BLUE_MINION:] = 0.0
    lane.entities["hp"][BLUE_MINION] = 1e6
    place(lane, BLUE_MINION, 13.0, 2.0)
    place(lane, BLUE_HERO, 13.5, -1.0)
    return lane


def target(state: MatchState) -> int:
    return int(state.entities["target"][RED_TOWER])


def test_tower_shoots_minions_before_heroes_even_nearer_ones(siege: MatchState) -> None:
    play(siege, 1)
    assert target(siege) == BLUE_MINION
    siege.entities["hp"][BLUE_MINION] = 0.0
    play(siege, 1)
    assert target(siege) == BLUE_HERO


def test_tower_hits_once_a_second_and_only_in_reach(match: MatchState) -> None:
    tower, hero = match.config.tower, match.config.hero
    reach = tower.radius + tower.attack_range + hero.radius
    place(match, BLUE_HERO, match.config.tower_x - reach - 0.01, 0.0)
    play(match, 40)
    assert match.entities["hp"][BLUE_HERO] == hero.max_hp
    place(match, BLUE_HERO, match.config.tower_x - reach + 0.01, 0.0)
    play(match, 41)
    assert match.entities["hp"][BLUE_HERO] == hero.max_hp - 3 * tower.attack_damage


@pytest.mark.parametrize("strike", [attack(RED_HERO), lance(0.0, 1.0)])
def test_tower_turns_on_a_hero_who_hurts_its_hero_until_they_leave(
    siege: MatchState, strike: Order
) -> None:
    place(siege, RED_HERO, 13.5, 1.0)
    play(siege, 1)
    assert target(siege) == BLUE_MINION
    play(siege, 3, blue=strike)
    assert target(siege) == BLUE_HERO
    play(siege, 30)
    assert target(siege) == BLUE_HERO  # it does not forget while the hero stays

    place(siege, BLUE_HERO, 0.0, 0.0)
    play(siege, 1)
    assert target(siege) == BLUE_MINION


def test_tower_ignores_fights_out_of_its_reach(match: MatchState) -> None:
    place(match, BLUE_HERO, 0.0, 0.0)
    place(match, RED_HERO, 5.0, 0.0)
    play(match, 5, blue=attack(RED_HERO))
    assert target(match) == -1


def test_base_cannot_be_hurt_while_its_tower_stands(match: MatchState) -> None:
    place(match, BLUE_HERO, 25.5, 5.0)
    place(match, RED_HERO, 0.0, 0.0)
    play(match, 25, blue=attack(RED_BASE))
    assert match.entities["hp"][RED_BASE] == match.config.base.max_hp
    match.entities["hp"][RED_TOWER] = 0.0
    play(match, 1, blue=attack(RED_BASE))
    assert match.entities["hp"][RED_BASE] < match.config.base.max_hp


def test_minions_leave_a_protected_base_alone_and_attack_it_once_exposed(siege: MatchState) -> None:
    place(siege, BLUE_HERO, 0.0, 0.0)
    place(siege, RED_HERO, 0.0, 7.0)
    place(siege, BLUE_MINION, 22.0, 2.0)
    play(siege, 1, red=order(move=(0, 1)))
    assert siege.entities["target"][BLUE_MINION] != RED_BASE
    siege.entities["hp"][RED_TOWER] = 0.0
    play(siege, 60)
    assert siege.entities["target"][BLUE_MINION] == RED_BASE
    assert siege.entities["hp"][RED_BASE] < siege.config.base.max_hp


def test_a_tower_keeps_shooting_a_hero_when_minions_arrive_later(siege: MatchState) -> None:
    place(siege, BLUE_MINION, 0.0, 2.0)
    play(siege, 1)
    assert target(siege) == BLUE_HERO
    place(siege, BLUE_MINION, 13.0, 2.0)
    play(siege, 1)
    assert target(siege) == BLUE_HERO


@pytest.mark.parametrize("config", [MatchConfig(), three_lanes(3)])
def test_towers_and_bases_outrange_every_hero(config: MatchConfig) -> None:
    for building in (config.tower, config.base):
        assert all(building.attack_range > config.stats_of(hero).attack_range for hero in HEROES)


def test_a_base_shoots_a_hero_who_comes_without_minions(siege: MatchState) -> None:
    siege.entities["hp"][RED_TOWER] = 0.0
    place(siege, RED_HERO, 0.0, 7.0)
    place(siege, BLUE_MINION, 0.0, 2.0)
    place(siege, BLUE_HERO, 18.0, 0.0)  # as far away as it can hit the base from
    log = play(siege, 20, blue=attack(RED_BASE))
    shots = [e for events in log for e in events if e["source"] == RED_BASE]
    assert [(e["target"], e["amount"]) for e in shots] == [(BLUE_HERO, 120.0)]
    place(siege, BLUE_HERO, 0.0, 0.0)
    play(siege, 1)
    place(siege, BLUE_MINION, 22.0, 2.0)
    place(siege, BLUE_HERO, 18.0, 0.0)
    play(siege, 30, blue=attack(RED_BASE))
    assert siege.entities["target"][RED_BASE] == BLUE_MINION  # minions take the fire
