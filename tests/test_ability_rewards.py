"""What `careful` rewards pay for abilities: only what they achieved, and never enough to cheat."""

from dataclasses import replace

import numpy as np
import pytest

from environment.rewards import ACHIEVEMENTS, POINT, PRICES, abilities, need
from simulation import COMMAND, Action, MatchConfig, MatchState, new_match, step
from tests.helpers import BLUE_HERO, RED_HERO, STAY, Order, attack, order, place, play

COLUMN = ACHIEVEMENTS.index("abilities")
RENEW, WELLSPRING = order(action=Action.SELF_HEAL), order(action=Action.AREA_HEAL)
FIRST, SECOND = Action.ABILITY_1, Action.ABILITY_2
FORWARD = (1.0, 0.0)


def fight(hero: str, team: int = 1) -> MatchState:
    """Two teams of one hero on level 3, one unit from each other, without minions."""
    config = MatchConfig(roster=(hero,), heroes_per_team=team)
    match = new_match(replace(config, waves_at_once=0), seed=0)
    match.entities["level"][: 2 * team] = 3
    for slot in range(2 * team):
        place(match, slot, -0.75 if slot % 2 == 0 else 0.75, slot // 2 * 1.2)
    return match


def paid(match: MatchState, ticks: int, blue: Order, red: Order = STAY) -> list[float]:
    """Points of each hero for its abilities. The orders are given once."""
    heroes = 2 * match.config.heroes_per_team
    earned, idle = np.zeros((heroes, len(ACHIEVEMENTS))), [STAY] * (heroes - 2)
    for tick in range(ticks):
        shields = match.entities["shield"][:heroes].copy()
        given = [blue, red, *idle] if tick == 0 else [STAY] * heroes
        step(match, np.array(given, COMMAND))
        events, now = match.events, match.tick - 1
        abilities(match.entities, events, len(events), match.rules, now, shields, earned)
    assert not np.delete(earned, COLUMN, axis=1).any()
    points: list[float] = (earned[:, COLUMN] / POINT).tolist()
    return points


def test_a_heal_pays_by_need_and_costs_when_it_is_wasted() -> None:
    for share, expected in (
        (0.10, 0.8),
        (0.29, 0.8),
        (0.31, 0.4),
        (0.49, 0.4),
        (0.60, 0.0),
        (0.90, -0.24),  # 15 of 25% are wasted
        (0.99, -0.384),
        (1.00, 0.0),  # refused, and the ability stays ready
    ):
        match = fight("kestrel")
        match.entities["hp"][BLUE_HERO] = share * 600.0
        assert paid(match, 1, RENEW) == pytest.approx([expected, 0.0]), share


def test_healing_a_teammate_pays_more_than_healing_oneself() -> None:
    def shared(own: float, mate: float) -> float:
        match = fight("kestrel", team=2)
        match.entities["hp"][[0, 2]] = own * 600.0, mate * 600.0
        points = paid(match, 1, WELLSPRING)
        assert points[1:] == [0.0, 0.0, 0.0]
        return points[0]

    assert shared(own=0.4, mate=1.0) == pytest.approx(0.12)
    assert shared(own=0.2, mate=1.0) == pytest.approx(0.24)
    assert shared(own=0.7, mate=1.0) == 0.0
    assert shared(own=1.0, mate=0.7) == pytest.approx(0.225)
    assert shared(own=1.0, mate=0.4) == pytest.approx(0.45)
    assert shared(own=1.0, mate=0.2) == pytest.approx(0.675)


def test_healing_minions_pays_nothing() -> None:
    match = new_match(MatchConfig(), seed=0)
    play(match, 1)
    units = match.entities
    minion = int(np.flatnonzero((units["kind"] == 3) & (units["team"] == 0))[0])
    place(match, BLUE_HERO, units["x"][minion], units["y"][minion])
    units["hp"][minion] = 50.0
    assert paid(match, 1, WELLSPRING) == [0.0, 0.0]
    assert units["hp"][minion] > 50.0


@pytest.mark.parametrize(
    ("hero", "action", "expected"),
    [
        ("bastion", FIRST, 0.30),  # Quake: 0.75 s
        ("bastion", Action.ULTIMATE, 0.40),  # Avalanche: 1 s
        ("willow", FIRST, 0.25),  # Snare: held for 1.25 s, but able to fight
        ("willow", Action.ULTIMATE, 0.25),  # Wildbloom
        ("kestrel", FIRST, 0.0),  # a Lance only hurts, which is paid as damage
        ("kestrel", Action.ULTIMATE, 0.0),
    ],
)
def test_holding_a_hero_pays_for_the_time(hero: str, action: Action, expected: float) -> None:
    cast = order(action=action, aim=FORWARD)
    assert paid(fight(hero), 40, cast) == pytest.approx([expected, 0.0])
    away = fight(hero)
    place(away, RED_HERO, 0.0, 12.0)
    assert paid(away, 40, cast) == [0.0, 0.0]  # it hits nobody


def test_an_attack_on_a_hero_that_is_held_already_pays_nothing() -> None:
    match = fight("bastion")
    paid(match, 1, order(action=FIRST))
    assert paid(match, 10, attack(RED_HERO)) == [0.0, 0.0]


def test_a_shield_pays_for_what_it_absorbs() -> None:
    match = fight("bastion")
    hp, hit = 850.0, float(match.entities["attack_damage"][RED_HERO])
    assert paid(match, 1, order(action=SECOND)) == [0.0, 0.0]  # raising it is worth nothing
    assert paid(match, 5, STAY, attack(BLUE_HERO)) == pytest.approx([4.0 * hit / hp, 0.0])
    assert match.entities["hp"][BLUE_HERO] == hp
    assert paid(match, 80, STAY) == [0.0, 0.0]  # neither is letting it run out


def test_getting_hurt_to_be_healed_never_pays() -> None:
    """Both teams together could farm this otherwise: hurting pays one, healing the other."""
    damage = PRICES[ACHIEVEMENTS.index("hero_damage")]
    match = fight("kestrel", team=2)
    for share in np.linspace(0.05, 0.95, 19):
        match.entities["hp"][:4] = share * 600.0
        match.entities["self_heal_ready"][0] = match.entities["area_heal_ready"][0] = 0
        match.entities["mana"][0] = 300.0
        assert paid(match, 1, RENEW)[0] <= damage * match.config.renew_share * 0.7
        match.entities["hp"][:4] = share * 600.0
        given = paid(match, 1, WELLSPRING)[0]
        assert given < damage * match.config.wellspring_share * 2  # two heroes were hurt for it
    assert [need(share) for share in (0.29, 0.31, 0.49, 0.51)] == [2, 1, 1, 0]
