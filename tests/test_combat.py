import numpy as np
import pytest

from simulation import (
    TICKS_PER_SECOND,
    Action,
    EventKind,
    MatchConfig,
    MatchState,
    Outcome,
    new_match,
    step,
)
from tests.helpers import (
    BLUE_BASE,
    BLUE_HERO,
    BLUE_TOWER,
    RED_BASE,
    RED_HERO,
    RED_TOWER,
    attack,
    order,
    orders,
    place,
    play,
    position,
)


@pytest.fixture
def duel(match: MatchState) -> MatchState:
    """The two heroes face each other in the middle, well within attack range."""
    place(match, BLUE_HERO, -2.0, 0.0)
    place(match, RED_HERO, 2.0, 0.0)
    return match


def test_attacks_land_once_per_period(duel: MatchState) -> None:
    log = play(duel, 2 * TICKS_PER_SECOND + 1, blue=attack(RED_HERO))
    hits = [tick for tick, events in enumerate(log) if len(events)]
    assert hits == [0, 20, 40]
    first = log[0][0]
    damage = duel.config.hero.attack_damage
    assert first.tolist() == (EventKind.DAMAGE, BLUE_HERO, RED_HERO, damage, Action.ATTACK)
    assert duel.entities["hp"][RED_HERO] == duel.config.hero.max_hp - 3 * damage


@pytest.mark.parametrize(("extra", "lands"), [(-0.01, True), (0.01, False)])
def test_range_is_measured_between_the_edges_of_bodies(
    match: MatchState, extra: float, lands: bool
) -> None:
    hero, tower = match.config.hero, match.config.tower
    reach = hero.radius + hero.attack_range + tower.radius
    place(match, BLUE_HERO, match.config.tower_x - reach - extra, 0.0)
    play(match, 1, blue=attack(RED_TOWER))
    assert bool(match.entities["hp"][RED_TOWER] < tower.max_hp) is lands


def test_attacks_on_allies_and_the_dead_do_nothing(duel: MatchState) -> None:
    place(duel, BLUE_HERO, -13.0, 0.0)
    log = play(duel, 1, blue=attack(BLUE_TOWER)) + play(duel, 1, blue=attack(BLUE_HERO))
    place(duel, BLUE_HERO, -2.0, 0.0)
    duel.entities["hp"][RED_HERO] = 0.0
    duel.entities["respawn_at"][RED_HERO] = 1000
    log += play(duel, 1, blue=attack(RED_HERO), red=attack(BLUE_HERO))
    assert sum(len(events) for events in log) == 0
    assert duel.entities["attack_ready"][BLUE_HERO] == 0


def test_attacking_costs_a_quarter_second_of_standing_still(duel: MatchState) -> None:
    fight_and_walk = order(move=(0, 1), action=Action.ATTACK, target=RED_HERO)
    play(duel, 1, blue=fight_and_walk)
    before = position(duel, BLUE_HERO)
    play(duel, 5, blue=fight_and_walk)
    assert position(duel, BLUE_HERO).tolist() == before.tolist()
    play(duel, 1, blue=fight_and_walk)
    assert position(duel, BLUE_HERO)[1] > before[1]


def test_two_heroes_can_kill_each_other_on_the_same_tick(duel: MatchState) -> None:
    duel.entities["hp"][[BLUE_HERO, RED_HERO]] = 1.0
    events = play(duel, 1, blue=attack(RED_HERO), red=attack(BLUE_HERO))[0]
    assert duel.entities["hp"][[BLUE_HERO, RED_HERO]].tolist() == [0.0, 0.0]
    deaths = events[events["kind"] == EventKind.DEATH]
    assert deaths[["source", "target"]].tolist() == [(RED_HERO, BLUE_HERO), (BLUE_HERO, RED_HERO)]


def test_kills_and_deaths_are_counted(duel: MatchState) -> None:
    duel.entities["hp"][RED_HERO] = 1.0
    play(duel, 1, blue=attack(RED_HERO))
    play(duel, 200)
    duel.entities["hp"][RED_HERO] = 1.0
    place(duel, RED_HERO, -9.0, 0.0)  # the blue tower gets this one
    play(duel, 1)
    assert duel.entities["deaths"][:2].tolist() == [0, 2]
    assert duel.entities["kills"][:4].tolist() == [1, 0, 0, 0]


def test_a_dead_hero_returns_home_at_full_strength_after_the_respawn_time(duel: MatchState) -> None:
    duel.entities["hp"][RED_HERO] = 1.0
    duel.entities["mana"][RED_HERO] = 0.0
    play(duel, 1, blue=attack(RED_HERO))
    wait = round(duel.config.respawn_time * TICKS_PER_SECOND)

    grave = position(duel, RED_HERO)
    log = play(duel, wait - 1, red=order(move=(-1, 0), action=Action.ATTACK, target=BLUE_HERO))
    assert sum(len(events) for events in log) == 0
    assert duel.entities["hp"][RED_HERO] == 0.0
    assert position(duel, RED_HERO).tolist() == grave.tolist()

    events = play(duel, 1)[0]
    assert events["kind"].tolist() == [EventKind.RESPAWN]
    hero = duel.entities[RED_HERO]
    assert (hero["hp"], hero["mana"]) == (hero["max_hp"], hero["max_mana"])
    assert position(duel, RED_HERO).tolist() == [duel.config.hero_spawn_x, 1.0]


def test_fountain_heals_only_at_home_and_never_past_the_maximum(match: MatchState) -> None:
    units, config = match.entities, match.config
    units["hp"][[BLUE_HERO, RED_HERO]] = 100.0
    edge = config.fountain_radius  # to the side: in front of it stands the base
    place(match, BLUE_HERO, -config.hero_spawn_x, edge - 0.01)
    place(match, RED_HERO, config.hero_spawn_x, edge + 0.01)
    play(match, TICKS_PER_SECOND)
    healed = 100.0 + config.fountain_rate * config.hero.max_hp
    np.testing.assert_allclose(units["hp"][[BLUE_HERO, RED_HERO]], [healed, 100.0])
    play(match, 20 * TICKS_PER_SECOND)
    assert units["hp"][BLUE_HERO] == config.hero.max_hp


def test_nobody_heals_in_the_enemys_fountain(match: MatchState) -> None:
    match.entities["hp"][RED_HERO] = 100.0
    match.entities["attack_damage"][BLUE_BASE] = 0.0  # it would shoot
    place(match, BLUE_HERO, 0.0, 0.0)
    place(match, RED_HERO, -match.config.hero_spawn_x, 1.0)
    play(match, 5 * TICKS_PER_SECOND)
    assert match.entities["hp"][RED_HERO] == 100.0


def test_a_base_wins_against_a_hero_alone(match: MatchState) -> None:
    match.entities["hp"][RED_TOWER] = 0.0
    place(match, BLUE_HERO, 20.0, 0.0)
    place(match, RED_HERO, -20.0, 5.0)
    play(match, 12 * TICKS_PER_SECOND, blue=attack(RED_BASE))
    assert match.entities["deaths"][BLUE_HERO] == 1
    assert match.entities["hp"][RED_BASE] > 0.5 * match.config.base.max_hp


def test_mana_returns_slowly_everywhere_but_not_to_the_dead(duel: MatchState) -> None:
    duel.entities["mana"][[BLUE_HERO, RED_HERO]] = 0.0
    duel.entities["hp"][RED_HERO] = 0.0
    duel.entities["respawn_at"][RED_HERO] = 1000
    play(duel, TICKS_PER_SECOND)
    np.testing.assert_allclose(
        duel.entities["mana"][[BLUE_HERO, RED_HERO]], [duel.config.mana_regen, 0.0]
    )


def test_a_hero_can_win_by_shooting_the_base() -> None:
    match = new_match(MatchConfig(waves_at_once=0, passives=0), seed=0)
    match.entities["hp"][RED_TOWER] = 0.0
    match.entities["attack_damage"][RED_BASE] = 0.0  # or it would win against a hero alone
    place(match, BLUE_HERO, 21.0, 0.0)
    place(match, RED_HERO, -20.0, 5.0)
    while match.outcome == Outcome.ONGOING:
        step(match, orders(blue=attack(RED_BASE)))
    assert match.outcome is Outcome.BLUE_WIN
    hits = np.ceil(match.config.base.max_hp / match.config.hero.attack_damage)
    assert match.tick == (hits - 1) * TICKS_PER_SECOND + 1  # long before the siege
