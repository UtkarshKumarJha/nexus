"""Lancefall, Avalanche and Wildbloom: from level 3 on, one at a time, each where it was put."""

from dataclasses import replace

import numpy as np
import pytest

from simulation import COMMAND, Action, EventKind, MatchConfig, MatchState, new_match, step
from tests.helpers import BLUE_HERO, RED_HERO, Order, order, place, play, position


def duel(hero: str, config: MatchConfig | None = None) -> MatchState:
    """Two of this hero at the third level in the open middle, 6 units apart."""
    match = new_match(replace(config or MatchConfig(), roster=(hero,), waves_at_once=0), seed=0)
    match.entities["level"][:2] = 3
    place(match, BLUE_HERO, -3.0, 0.0)
    place(match, RED_HERO, 3.0, 0.0)
    return match


def ultimate(x: float = 0.0, y: float = 0.0) -> Order:
    return order(action=Action.ULTIMATE, aim=(x, y))


def losses(match: MatchState, slot: int, ticks: int, blue: Order, red: Order) -> list[float]:
    """The damage a hero takes in each tick."""
    log = play(match, ticks, blue, red)
    return [
        float(e["amount"][(e["kind"] == EventKind.DAMAGE) & (e["target"] == slot)].sum())
        for e in log
    ]


@pytest.mark.parametrize("hero", ["kestrel", "bastion", "willow"])
def test_an_ultimate_needs_its_level_and_waits_for_its_cooldown(hero: str) -> None:
    match = duel(hero)
    match.entities["level"][BLUE_HERO] = 2
    assert len(play(match, 1, ultimate(6, 0))[0]) == 0
    match.entities["level"][BLUE_HERO] = 3
    mana = float(match.entities["mana"][BLUE_HERO])
    events = play(match, 1, ultimate(6, 0))[0]
    assert events[0].tolist() == (EventKind.CAST, BLUE_HERO, -1, Action.ULTIMATE, 0)
    assert match.entities["mana"][BLUE_HERO] <= mana - 100.0
    log = play(match, 30 * 20, ultimate(6, 0))
    assert not any((e["kind"][e["source"] == BLUE_HERO] == EventKind.CAST).any() for e in log)


def test_lancefall_hurts_whoever_stays_and_spares_whoever_leaves() -> None:
    config = MatchConfig()
    whole = config.lancefall_damage + 2 * config.ability_per_level
    match = duel("kestrel")
    taken = losses(match, RED_HERO, 60, ultimate(6, 0), order())
    assert [tick for tick, damage in enumerate(taken) if damage] == [10, 20, 30, 40]
    assert sum(taken) == pytest.approx(whole)

    match = duel("kestrel")
    taken = losses(match, RED_HERO, 60, ultimate(6, 0), order(move=(1, 0)))
    assert sum(taken) == pytest.approx(whole / 4)  # out of 2.5 units before the second pulse


def test_lancefall_lands_at_the_end_of_its_range_and_outlives_its_hero() -> None:
    config = MatchConfig()
    match = duel("kestrel")
    play(match, 1, ultimate(100, 0))
    where = match.entities[["ultimate_x", "ultimate_y"]][BLUE_HERO].tolist()
    assert where == pytest.approx((-3.0 + config.lancefall_range, 0.0))
    place(match, RED_HERO, 5.0, 0.0)
    match.entities["hp"][BLUE_HERO], match.entities["respawn_at"][BLUE_HERO] = 0.0, 1000
    assert sum(losses(match, RED_HERO, 45, order(), order())) > 300.0


def test_avalanche_lands_on_the_enemy_and_stuns_everyone_there() -> None:
    config = MatchConfig()
    match = duel("bastion")
    taken = losses(match, RED_HERO, 13, ultimate(4.5, 0), order())
    assert [tick for tick, damage in enumerate(taken) if damage] == [12]  # 0.6 s in the air
    assert sum(taken) == config.avalanche_damage + 2 * config.ability_per_level
    assert position(match, BLUE_HERO)[0] == pytest.approx(1.5)
    x = position(match, RED_HERO)[0]
    play(match, 20, red=order(move=(1, 0)))
    assert position(match, RED_HERO)[0] == pytest.approx(x)
    play(match, 1, red=order(move=(1, 0)))
    assert position(match, RED_HERO)[0] > x


def test_avalanche_is_refused_while_rooted_and_ends_with_death() -> None:
    match = duel("bastion")
    match.entities["rooted_until"][BLUE_HERO] = 5
    assert len(play(match, 1, ultimate(5, 0))[0]) == 0
    match.entities["rooted_until"][BLUE_HERO] = 0
    play(match, 3, ultimate(5, 0))
    match.entities["hp"][BLUE_HERO], match.entities["respawn_at"][BLUE_HERO] = 0.0, 1000
    assert sum(losses(match, RED_HERO, 20, order(), order())) == 0.0


def test_wildbloom_roots_enemies_first_and_then_heals_only_friends_inside() -> None:
    config = MatchConfig(passives=0)  # she would heal by standing there, too
    healing = config.wildbloom_amount + 2 * config.ability_per_level
    match = duel("willow", config)
    units = match.entities
    units["hp"][:2] = 100.0, 400.0
    place(match, RED_HERO, 0.0, 0.0)
    walk = order(move=(1, 0))
    play(match, 1, ultimate(), walk)
    hurt = 400.0 - config.wildbloom_damage - 2 * config.ability_per_level
    x = position(match, RED_HERO)[0]
    play(match, 25, red=walk)  # 1.25 s
    assert position(match, RED_HERO)[0] == pytest.approx(x)
    assert units["hp"][BLUE_HERO] == pytest.approx(100.0 + healing * 2 / 8)
    play(match, 60, red=walk)
    assert position(match, RED_HERO)[0] > x
    assert units["hp"][[BLUE_HERO, RED_HERO]] == pytest.approx([100.0 + healing, hurt])


@pytest.mark.parametrize("hero", ["kestrel", "bastion", "willow"])
def test_both_sides_lose_the_same_to_the_same_ultimate(hero: str) -> None:
    match = duel(hero)
    place(match, BLUE_HERO, -1.5, 0.5)
    place(match, RED_HERO, 1.5, -0.5)
    commands = np.array([ultimate(3, -1), ultimate(-3, 1)], COMMAND)
    lowest = 1e9
    for _ in range(60):
        step(match, commands)
        blue, red = match.entities["hp"][:2]
        assert blue == red
        lowest = min(lowest, blue)
    assert lowest < match.entities["max_hp"][BLUE_HERO]
