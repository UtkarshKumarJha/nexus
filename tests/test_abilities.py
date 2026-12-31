import numpy as np
import pytest

from simulation import Action, EventKind, MatchState
from tests.helpers import (
    BLUE_HERO,
    RED_HERO,
    attack,
    lance,
    order,
    place,
    play,
    position,
    slipstep,
)


@pytest.fixture
def arena(match: MatchState) -> MatchState:
    """Heroes in the open middle, 6 units apart."""
    place(match, BLUE_HERO, -3.0, 0.0)
    place(match, RED_HERO, 3.0, 0.0)
    return match


def test_lance_flies_and_hits_the_enemy_hero_once(arena: MatchState) -> None:
    config = arena.config
    log = play(arena, 20, blue=lance(5, 0))
    hits = [
        (tick, *event.tolist())
        for tick, events in enumerate(log)
        for event in events
        if event["kind"] == EventKind.DAMAGE
    ]
    # 6 units minus both radii is 5.2 units, at 0.7 per tick: contact during the 8th step.
    lance_hit = (BLUE_HERO, RED_HERO, config.lance_damage, Action.ABILITY_1)
    assert hits == [(7, EventKind.DAMAGE, *lance_hit)]
    assert log[0][0].tolist() == (EventKind.CAST, BLUE_HERO, -1, Action.ABILITY_1, 0)
    assert arena.entities["hp"][RED_HERO] == config.hero.max_hp - config.lance_damage


@pytest.mark.parametrize(("offset", "touches"), [(0.79, True), (0.81, False)])
def test_lance_can_be_dodged_by_leaving_its_path(
    arena: MatchState, offset: float, touches: bool
) -> None:
    place(arena, RED_HERO, 3.0, offset)
    play(arena, 20, blue=lance(1, 0))
    assert bool(arena.entities["hp"][RED_HERO] < arena.config.hero.max_hp) is touches


def test_lance_never_skips_a_target_whatever_the_distance(arena: MatchState) -> None:
    for distance in np.linspace(0.0, 8.7, 88):
        units = arena.entities
        units["hp"][RED_HERO], units["mana"][BLUE_HERO] = 600.0, 300.0
        units["ability_1_ready"][BLUE_HERO] = 0
        place(arena, BLUE_HERO, -4.0, 0.0)
        place(arena, RED_HERO, -4.0 + distance, 0.0)
        play(arena, 1, blue=lance(1, 0))
        play(arena, 12)
        assert units["hp"][RED_HERO] < 600.0, distance


def test_lance_ends_at_its_range(arena: MatchState) -> None:
    config = arena.config
    reach = config.lance_range + config.lance_radius + config.hero.radius
    place(arena, RED_HERO, -3.0 + reach + 0.01, 0.0)
    play(arena, 30, blue=lance(1, 0))
    assert arena.entities["hp"][RED_HERO] == config.hero.max_hp
    assert arena.projectiles["left"][BLUE_HERO] == 0.0
    assert arena.projectiles["x"][BLUE_HERO] == pytest.approx(-3.0 + config.lance_range)


def test_lance_passes_over_towers(match: MatchState) -> None:
    place(match, BLUE_HERO, 12.0, 0.0)
    place(match, RED_HERO, 18.0, 0.0)
    play(match, 20, blue=lance(1, 0))
    assert match.entities["hp"][RED_HERO] < match.config.hero.max_hp
    assert (match.entities["hp"][2:] == match.entities["max_hp"][2:]).all()


def test_abilities_cost_mana_and_wait_for_their_cooldown(arena: MatchState) -> None:
    config = arena.config
    log = play(arena, 121, blue=lance(0, 1))
    casts = [t for t, events in enumerate(log) if (events["kind"] == EventKind.CAST).any()]
    assert casts == [0, 120]
    regained = 120 * config.mana_regen / 20
    expected = min(config.hero.max_mana - config.lance_mana + regained, config.hero.max_mana)
    assert arena.entities["mana"][BLUE_HERO] == pytest.approx(expected - config.lance_mana, abs=0.3)


@pytest.mark.parametrize("ability", [lance(1, 0), slipstep(1, 0)])
def test_unavailable_abilities_do_nothing_and_cost_nothing(
    arena: MatchState, ability: tuple[float, float, float, float, int, int]
) -> None:
    hero = arena.entities[BLUE_HERO]
    hero["mana"] = 10.0
    assert len(play(arena, 1, blue=ability)[0]) == 0
    assert hero["mana"] == pytest.approx(10.2)
    hero["mana"] = 300.0
    unaimed = (0.0, 0.0, 0.0, 0.0, ability[4], -1)
    assert len(play(arena, 1, blue=unaimed)[0]) == 0
    hero["hp"], hero["respawn_at"] = 0.0, 1000
    assert len(play(arena, 1, blue=ability)[0]) == 0
    assert (hero["ability_1_ready"], hero["ability_2_ready"]) == (0, 0)


def test_slipstep_covers_its_distance_and_then_control_returns(arena: MatchState) -> None:
    config = arena.config
    play(arena, 1, blue=slipstep(0, 3))
    play(arena, 4, blue=order(move=(-1, 0)))
    assert position(arena, BLUE_HERO) == pytest.approx([-3.0, config.slipstep_distance])
    play(arena, 1, blue=order(move=(-1, 0)))
    assert position(arena, BLUE_HERO)[0] < -3.0


def test_slipstep_escapes_the_pause_after_an_attack(arena: MatchState) -> None:
    play(arena, 1, blue=attack(RED_HERO))
    play(arena, 1, blue=slipstep(-1, 0))
    play(arena, 1)
    assert position(arena, BLUE_HERO)[0] < -3.0


def test_slipstep_makes_lance_ready_again_but_never_two_fly_at_once(arena: MatchState) -> None:
    config = arena.config
    place(arena, RED_HERO, 4.9, 0.0)  # at the very end of a Lance: 8 minus the radii
    play(arena, 1, blue=lance(1, 0))
    play(arena, 1, blue=slipstep(0, 0.001))
    log = play(arena, 30, blue=lance(1, 0))
    casts = [t for t, events in enumerate(log) if (events["kind"] == EventKind.CAST).any()]
    assert casts == [10]  # tick 12 of the match: the first Lance flew from tick 0 to 11
    assert arena.entities["hp"][RED_HERO] <= config.hero.max_hp - config.lance_damage
    play(arena, 100)  # 5 s after the dash, and Lance would still wait without it
    play(arena, 1, blue=slipstep(-1, 0))
    log = play(arena, 6, blue=lance(1, 0))
    assert (log[0]["kind"] == EventKind.CAST).any()


def test_slipstep_stops_at_the_map_edge(arena: MatchState) -> None:
    config = arena.config
    place(arena, BLUE_HERO, 0.0, config.half_width - 1.0)
    play(arena, 6, blue=slipstep(0, 1))
    assert position(arena, BLUE_HERO)[1] == config.half_width - config.hero.radius
