"""Fog of war: a team only knows what is near one of its units."""

from dataclasses import replace

import numpy as np
import pytest

from agents.scripted import nearest_enemy_hero
from backend.arena import contest
from backend.protocol import snapshot
from environment.observation import feature_names, observation
from simulation import Kind, MatchConfig, MatchState, new_match
from simulation.config import three_lanes
from simulation.vision import sees, visible
from tests.helpers import place

QUIET = replace(three_lanes(2), waves_at_once=0)
BLUE, RED, ALLY, OTHER = range(4)


@pytest.fixture
def match() -> MatchState:
    """Everyone in the open middle of the map, far from every building."""
    match = new_match(QUIET, seed=0)
    for slot, (x, y) in enumerate(((-5.0, 0.0), (5.0, 0.0), (-5.0, 21.0), (5.0, -21.0))):
        place(match, slot, x, y)
    return match


def seen(match: MatchState, slot: int) -> dict[str, float]:
    values = observation(match.entities, match.projectiles, match.rules, match.tick, slot)
    return dict(zip(feature_names(match.entities, slot), values.tolist(), strict=True))


def test_a_hero_sees_twelve_units_far_and_shares_it_with_its_team(match: MatchState) -> None:
    units, rules = match.entities, match.rules
    assert sees(units, rules, 0, RED)
    assert not sees(units, rules, 0, OTHER)
    place(match, RED, 7.5, 0.0)
    assert not sees(units, rules, 0, RED)
    place(match, ALLY, 0.0, 5.0)  # near enough, so both know
    assert sees(units, rules, 0, RED)
    units["hp"][ALLY] = 0.0  # the dead see nothing
    assert not sees(units, rules, 0, RED)


def test_buildings_and_the_own_team_are_always_seen_and_the_dead_never(match: MatchState) -> None:
    units = match.entities
    known = visible(units, match.rules, 0)
    buildings = np.isin(units["kind"], (Kind.TOWER, Kind.BASE))
    assert known[buildings].all()
    assert known[[BLUE, ALLY]].all()
    units["hp"][BLUE] = 0.0
    assert not visible(units, match.rules, 0)[BLUE]


def test_agents_do_not_see_hidden_heroes_and_know_that_they_are_hidden(match: MatchState) -> None:
    match.projectiles["left"][[RED, OTHER]] = 5.0  # both threw a Lance
    for slot in (RED, OTHER):
        for name in ("x", "y"):
            match.projectiles[name][slot] = match.entities[name][slot]
    view = seen(match, BLUE)
    near, far = "enemy.hero_0", "enemy.hero_1"
    assert (view[f"{near}.present"], view[f"{near}.hidden"], view[f"{near}.lance"]) == (1, 0, 1)
    assert (view[f"{far}.present"], view[f"{far}.hidden"], view[f"{far}.lance"]) == (0, 1, 0)
    assert view[f"{far}.dx"] == view[f"{far}.vx"] == 0.0
    match.entities["hp"][OTHER] = 0.0
    assert seen(match, BLUE)[f"{far}.hidden"] == 0.0


def test_what_a_hidden_hero_does_changes_nothing_in_the_view(match: MatchState) -> None:
    before = seen(match, BLUE)
    place(match, OTHER, 12.0, -20.0)
    match.entities["hp"][OTHER] = 100.0
    match.entities["cracked_until"][OTHER] = 50
    match.entities["vx"][OTHER] = 3.5
    assert seen(match, BLUE) == before


def test_bots_do_not_cheat(match: MatchState) -> None:
    units, rules = match.entities, match.rules
    assert nearest_enemy_hero(units, rules, BLUE) == RED
    place(match, RED, 20.0, 0.0)
    assert nearest_enemy_hero(units, rules, BLUE) == -1


def test_the_small_map_has_no_fog() -> None:
    match = new_match(MatchConfig(), seed=0)
    assert sees(match.entities, match.rules, 0, RED)


def test_heroes_that_cannot_see_what_they_hit_are_refused() -> None:
    with pytest.raises(ValueError, match="must see"):
        MatchConfig(hero_sight=6.0)


def test_players_are_only_told_what_their_team_sees() -> None:
    live = contest("human,idle", "idle", 0, config=QUIET).live
    units = live.match.entities
    for slot, (x, y) in enumerate(((-5.0, 0.0), (5.0, 0.0), (-5.0, 21.0), (5.0, -21.0))):
        place(live.match, slot, x, y)
    live.match.projectiles["left"][OTHER] = 5.0
    for name in ("x", "y"):
        live.match.projectiles[name][OTHER] = units[name][OTHER]
    everything, mine = snapshot(live), snapshot(live, 0)
    assert {RED, OTHER} <= {unit["id"] for unit in everything["units"]}
    assert everything["hidden"] == []
    assert OTHER not in {unit["id"] for unit in mine["units"]}
    assert mine["hidden"] == [
        {"id": OTHER, "hero": "bastion", "team": 1, "level": 1, "kills": 0, "deaths": 0}
    ]
    assert (len(everything["lances"]), len(mine["lances"])) == (1, 0)
    camps = {(unit["x"] > 0.0) for unit in mine["units"] if unit["kind"] == "camp"}
    assert camps == {False}  # those on the far side are out of sight
