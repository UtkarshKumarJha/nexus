"""What every hero can do to stay alive: Renew, Wellspring and Recall."""

import numpy as np
import pytest

from environment.observation import feature_names, observation
from environment.seat import Seat
from simulation import COMMAND, Action, EventKind, MatchState, step
from simulation.movement import at_home
from tests.helpers import BLUE_HERO, RED_HERO, attack, lance, order, place, play, position

RENEW = order(action=Action.SELF_HEAL)
WELLSPRING = order(action=Action.AREA_HEAL)
RECALL = order(action=Action.RECALL)


@pytest.fixture
def arena(match: MatchState) -> MatchState:
    """Heroes in the open middle, out of each other's reach."""
    place(match, BLUE_HERO, -8.0, 0.0)
    place(match, RED_HERO, 3.0, 0.0)
    return match


def test_renew_gives_back_a_share_of_the_own_hp_but_never_beyond_full(arena: MatchState) -> None:
    config, hero = arena.config, arena.entities[BLUE_HERO]
    hero["hp"] = 200.0
    events = play(arena, 1, RENEW)[0]
    assert hero["hp"] == 200.0 + config.renew_share * config.hero.max_hp
    assert events[1].tolist() == (EventKind.HEAL, BLUE_HERO, BLUE_HERO, 150.0, 0)
    assert len(play(arena, 1, RENEW)[0]) == 0  # waits for its cooldown
    hero["hp"], hero["self_heal_ready"] = 590.0, 0
    assert play(arena, 1, RENEW)[0]["amount"].tolist() == [Action.SELF_HEAL, 10.0]


def test_a_heal_that_helps_nobody_is_not_used_up(arena: MatchState) -> None:
    hero = arena.entities[BLUE_HERO]
    seat = Seat(arena, BLUE_HERO)
    for action, field in (
        (Action.SELF_HEAL, "self_heal_ready"),
        (Action.AREA_HEAL, "area_heal_ready"),
    ):
        assert not seat.look(arena).actions[action]
        assert len(play(arena, 1, order(action=action))[0]) == 0
        assert (hero[field], hero["mana"]) == (0, hero["max_mana"])


def test_wellspring_heals_heroes_and_minions_around_it(lane: MatchState) -> None:
    play(lane, 1)
    units, share = lane.entities, lane.config.wellspring_share
    minions = np.flatnonzero((units["kind"] == 3) & (units["hp"] > 0.0))
    near, foe, far = minions[:3].tolist()  # blue and red take turns
    place(lane, BLUE_HERO, -10.0, 6.0)
    for slot, x in ((near, -5.0), (far, -4.0), (foe, -6.5)):
        place(lane, slot, x, 6.0)
        units["hp"][slot] = 100.0
    units["hp"][BLUE_HERO] = 300.0
    events = play(lane, 1, WELLSPRING)[0]
    healed = events[events["kind"] == EventKind.HEAL]
    assert dict(zip(healed["target"].tolist(), healed["amount"].tolist(), strict=True)) == {
        BLUE_HERO: share * 600.0,
        near: share * units["max_hp"][near],
    }
    assert units["hp"][far] == 100.0


def test_recall_brings_a_hero_home_after_exactly_three_seconds(arena: MatchState) -> None:
    config = arena.config
    log = play(arena, 60, RECALL)
    assert log[0]["amount"].tolist() == [Action.RECALL]
    assert position(arena, BLUE_HERO).tolist() == [-8.0, 0.0]
    events = play(arena, 1)[0]
    assert events["kind"].tolist() == [EventKind.RECALL]
    assert at_home(arena.entities[BLUE_HERO], arena.rules)
    assert abs(position(arena, BLUE_HERO)[0]) == pytest.approx(config.hero_spawn_x)
    assert arena.entities["vx"][BLUE_HERO] == 0.0  # it did not run there
    assert len(play(arena, 1, RECALL)[0]) == 0  # nothing to gain from here


@pytest.mark.parametrize(
    "disturbance", [order(move=(0.1, 0)), lance(0, 1), attack(RED_HERO), RENEW, WELLSPRING]
)
def test_moving_or_acting_ends_a_recall(
    arena: MatchState, disturbance: tuple[float, float, float, float, int, int]
) -> None:
    play(arena, 30, RECALL)
    assert arena.entities["recall_at"][BLUE_HERO] == 60
    play(arena, 1, disturbance)
    assert arena.entities["recall_at"][BLUE_HERO] == 0
    play(arena, 60)
    assert position(arena, BLUE_HERO)[0] > -9.0


def test_any_hit_ends_a_recall_even_through_a_shield(arena: MatchState) -> None:
    place(arena, RED_HERO, -3.0, 0.0)
    arena.entities["shield"][BLUE_HERO], arena.entities["shield_until"][BLUE_HERO] = 500.0, 100
    play(arena, 30, RECALL)
    play(arena, 1, RECALL, attack(BLUE_HERO))
    assert arena.entities["hp"][BLUE_HERO] == 600.0
    assert arena.entities["recall_at"][BLUE_HERO] == 0


def test_an_agent_that_recalls_sees_it_through_unless_it_is_hit(arena: MatchState) -> None:
    seat, commands = Seat(arena, BLUE_HERO), np.zeros(2, COMMAND)
    assert seat.look(arena).actions[Action.RECALL]
    seat.order(arena, (1, Action.RECALL, 0), commands[BLUE_HERO])
    assert commands["move_x"][BLUE_HERO] == 0.0  # walking on would break it at once
    step(arena, commands)
    view = seat.look(arena)
    assert np.flatnonzero(view.moves).tolist() == [0]
    assert np.flatnonzero(view.actions).tolist() == [Action.NONE]
    assert view.targets.any(axis=1).all()  # every row can be sampled from
    place(arena, RED_HERO, -3.0, 0.0)
    play(arena, 1, red=attack(BLUE_HERO))
    assert seat.look(arena).moves.all()


def test_a_recall_and_an_ultimate_are_seen_by_both_sides(arena: MatchState) -> None:
    arena.entities["level"][RED_HERO] = 3
    play(arena, 1, RECALL, order(action=Action.ULTIMATE, aim=(-8, 0)))
    views = [
        dict(
            zip(
                feature_names(arena.entities, slot),
                observation(
                    arena.entities, arena.projectiles, arena.rules, arena.tick, slot
                ).tolist(),
                strict=True,
            )
        )
        for slot in (BLUE_HERO, RED_HERO)
    ]
    blue, red = views
    assert blue["self.recall_left"] == red["enemy.hero_0.recall_left"] == pytest.approx(59 / 60)
    assert blue["enemy.hero_0.ultimate_left"] == red["self.ultimate_left"] == pytest.approx(39 / 80)
    assert blue["enemy.hero_0.ultimate_dx"] == pytest.approx(3 / 15)  # from -8 to -5, ahead
    assert red["self.ultimate_dx"] == pytest.approx(8 / 15)  # ahead for red, too
    assert (blue["self.ultimate_wait"], red["self.ultimate_wait"]) == (
        1.0,
        pytest.approx(799 / 800),
    )
