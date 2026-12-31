"""Gold, items, cracks, full ultimates, and what makes a match end."""

import numpy as np
import pytest

from agents.arena import play_match
from agents.scripted import hunter, pusher
from backend.protocol import ITEMS as SHOWN_ITEMS
from simulation import (
    COMMAND,
    DT,
    TICKS_PER_SECOND,
    Action,
    EventKind,
    Kind,
    MatchConfig,
    MatchState,
    Outcome,
    new_match,
    step,
)
from simulation.combat import siege
from simulation.config import three_lanes
from simulation.contracts import Item
from simulation.items import cost
from tests.helpers import (
    BLUE_HERO,
    RED_HERO,
    RED_TOWER,
    Order,
    attack,
    lance,
    order,
    place,
    play,
)

RICH = 5000.0


def buy(item: Item) -> Order:
    return order(action=Action.BUY, target=item)


def dressed(match: MatchState, *items: Item) -> np.void:
    """The blue hero with these items, bought at home for free."""
    hero = match.entities[BLUE_HERO]
    for item in items:
        hero["gold"] = RICH
        play(match, 1, blue=buy(item))
    return hero


@pytest.mark.parametrize("item", Item)
def test_an_item_costs_its_price_once_and_only_at_home(match: MatchState, item: Item) -> None:
    hero, price = match.entities[BLUE_HERO], cost(item, match.rules)
    hero["gold"] = price - 1.0
    assert not len(play(match, 1, blue=buy(item))[0])  # not enough
    place(match, BLUE_HERO, 0.0, 0.0)
    hero["gold"] = RICH
    assert not len(play(match, 1, blue=buy(item))[0])  # too far from home
    place(match, BLUE_HERO, -match.config.hero_spawn_x, 0.0)
    event = play(match, 1, blue=buy(item))[0][0]
    assert (event["kind"], event["source"], event["amount"]) == (EventKind.BUY, BLUE_HERO, item)
    income = match.config.gold_per_second * DT
    assert hero["gold"] == pytest.approx(RICH - price + 2 * income)
    assert not len(play(match, 1, blue=buy(item))[0])  # one of each


def test_there_is_room_for_four_and_the_dead_can_shop(match: MatchState) -> None:
    hero = dressed(match, Item.WINDSTEEL, Item.BOOTS, Item.PLATE)
    hero["hp"], hero["respawn_at"], hero["gold"] = 0.0, 1000, RICH
    play(match, 1, blue=buy(Item.BLOODROOT))
    assert hero["hp"] == 0.0  # more hp do not bring it back
    assert hero["max_hp"] == match.config.hero.max_hp + match.config.bloodroot_hp
    play(match, 1, blue=buy(Item.SPLINTER))
    assert hero["items"] == 1 << Item.WINDSTEEL | 1 << Item.BOOTS | 1 << Item.PLATE | 1 << 5


def fight(match: MatchState, order: Order, ticks: int = 1) -> float:
    """What the red hero loses to an order of the blue one, 4 units away from it."""
    place(match, BLUE_HERO, -2.0, 0.0)
    place(match, RED_HERO, 2.0, 0.0)
    red = match.entities[RED_HERO]
    red["hp"] = red["max_hp"]
    play(match, ticks, blue=order)
    return float(red["max_hp"] - red["hp"])


def test_items_do_what_the_shop_promises(match: MatchState) -> None:
    config = match.config
    hero = dressed(match, Item.WINDSTEEL, Item.QUICKSTRING, Item.FARSIGHT, Item.BOOTS)
    assert hero["attack_damage"] == config.hero.attack_damage + config.windsteel_damage
    assert hero["attack_range"] == config.hero.attack_range * 1.25
    assert hero["attack_period"] == 16
    assert hero["move_speed"] == config.hero.move_speed + config.boots_speed
    fresh = new_match(config, 0)
    dressed(fresh, Item.SPLINTER)
    assert fight(fresh, lance(1, 0), 10) == pytest.approx(1.25 * config.lance_damage)
    assert fresh.entities["ability_1_ready"][BLUE_HERO] == 1 + round(0.8 * 6 * TICKS_PER_SECOND)
    fresh = new_match(config, 0)
    fresh.entities["items"][RED_HERO] = 1 << Item.PLATE
    assert fight(fresh, attack(RED_HERO)) == pytest.approx(
        (1 - config.plate_cut) * config.hero.attack_damage
    )


def test_bloodroot_heals_by_a_share_of_the_damage_to_units_only(match: MatchState) -> None:
    hero = dressed(match, Item.BLOODROOT)
    hero["hp"] = 300.0
    fight(match, attack(RED_HERO))
    assert hero["hp"] == pytest.approx(300.0 + 0.1 * hero["attack_damage"])
    place(match, BLUE_HERO, 10.0, 0.0)
    hero["hp"], hero["attack_ready"] = 300.0, 0
    match.entities["attack_damage"][RED_TOWER] = 0.0
    play(match, 1, blue=attack(RED_TOWER))
    assert hero["hp"] == 300.0


def test_breaker_hurts_buildings_more_and_heroes_as_before(match: MatchState) -> None:
    dressed(match, Item.BREAKER)
    damage = match.config.hero.attack_damage
    assert fight(match, attack(RED_HERO)) == damage
    place(match, BLUE_HERO, 10.0, 0.0)
    match.entities["attack_ready"][BLUE_HERO] = 0
    play(match, 1, blue=attack(RED_TOWER))
    assert match.entities["hp"][RED_TOWER] == match.config.tower.max_hp - 1.6 * damage


def test_every_item_is_in_the_shop_with_an_effect_that_can_be_filled_in() -> None:
    assert list(SHOWN_ITEMS) == list(Item)


def test_gold_goes_to_who_killed_it_and_less_to_a_teammate_close_by() -> None:
    match = new_match(MatchConfig(heroes_per_team=2, gold_per_second=0.0), 0)
    units, minion = match.entities, len(match.entities) - 1
    place(match, 0, 0.0, 0.0)
    place(match, 1, 30.0, 0.0)
    place(match, 3, 30.0, 3.0)
    before = units["gold"][:4].copy()
    for x, share in ((3.0, 0.4), (-20.0, 0.0)):
        place(match, 2, x, 1.0)
        place(match, minion, 2.0, 0.0)
        units["hp"][minion], units["max_hp"][minion], units["prize"][minion] = 1.0, 300.0, 20.0
        units["radius"][minion], units["attack_ready"][0] = 0.4, 0
        commands = np.zeros(4, COMMAND)
        commands["action"][0], commands["target"][0] = Action.ATTACK, minion
        step(match, commands)
        gained = units["gold"][:4] - before
        assert gained.tolist() == pytest.approx([20.0, 0.0, 20.0 * share, 0.0])
        before = units["gold"][:4].copy()


def test_an_ability_opens_a_crack_that_one_attack_closes(match: MatchState) -> None:
    config = match.config
    plain = fight(match, attack(RED_HERO))
    assert plain == config.hero.attack_damage
    fight(match, lance(1, 0), 10)
    match.entities["attack_ready"][BLUE_HERO] = 0
    assert fight(match, attack(RED_HERO)) == plain + config.fracture_damage
    match.entities["attack_ready"][BLUE_HERO] = 0
    assert fight(match, attack(RED_HERO)) == plain


def test_from_the_sixth_level_an_ultimate_is_stronger_and_ready_sooner(match: MatchState) -> None:
    config, done = match.config, []
    rain = order(action=Action.ULTIMATE, aim=(4, 0))
    for level in (5, 6):
        fresh = new_match(config, 0)
        fresh.entities["level"][BLUE_HERO] = level
        done.append((fight(fresh, rain, 45), int(fresh.entities["ultimate_ready"][BLUE_HERO])))
    grown = [config.lancefall_damage + more * config.ability_per_level for more in (4, 5)]
    assert [damage for damage, _ in done] == pytest.approx([grown[0], 1.25 * grown[1]])
    assert [ready for _, ready in done] == [800, 600]


def test_buildings_suffer_more_with_every_wave_of_the_siege(match: MatchState) -> None:
    starts, wave = (round(s * TICKS_PER_SECOND) for s in (180.0, 30.0))
    factors = [siege(match.rules, tick) for tick in (0, starts - 1, starts, starts + wave)]
    assert factors == pytest.approx([1.0, 1.0, 1.25, 1.5])
    match.tick = starts
    place(match, BLUE_HERO, 10.0, 0.0)
    play(match, 1, blue=attack(RED_TOWER))
    lost = match.config.tower.max_hp - match.entities["hp"][RED_TOWER]
    assert lost == pytest.approx(1.25 * match.config.hero.attack_damage)


def test_waves_grow_and_a_champion_leads_them_where_a_tower_has_fallen() -> None:
    lane = new_match(MatchConfig(), 0)
    config, units = lane.config, lane.entities
    lane.tick = round(5 * config.wave_interval * TICKS_PER_SECOND)
    units["hp"][RED_TOWER] = 0.0
    play(lane, 1)
    grown = 1.0 + 5 * config.wave_growth
    for team, champions in ((0, 1), (1, 0)):
        wave = units[(units["kind"] == Kind.MINION) & (units["team"] == team) & (units["hp"] > 0)]
        leaders = wave[wave["champion"] == 1]
        assert (len(wave), len(leaders)) == (4, champions)
        plain = wave[(wave["champion"] == 0) & (wave["attack_range"] < 1.0)]
        assert plain["max_hp"] == pytest.approx(config.melee.max_hp * grown)
        assert plain["attack_damage"] == pytest.approx(config.melee.attack_damage * grown)
        assert leaders["max_hp"] == pytest.approx(config.melee.max_hp * grown * config.champion_hp)


@pytest.mark.parametrize("config", [MatchConfig(), three_lanes(3)])
def test_most_matches_of_bots_end_with_a_fallen_base(config: MatchConfig) -> None:
    fell = 0
    for seed in range(1, 11):
        blue, red = (hunter, pusher) if seed % 2 else (pusher, hunter)
        match = play_match(blue, red, seed, config)
        bases = match.entities[match.entities["kind"] == Kind.BASE]
        assert match.outcome != Outcome.ONGOING
        fell += bool((bases["hp"] <= 0.0).any())
    assert fell >= 8
