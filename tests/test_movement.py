from dataclasses import replace

import numpy as np
import pytest

from simulation import (
    COMMAND,
    ENTITY,
    Action,
    Kind,
    MatchConfig,
    MatchState,
    new_match,
    rules_record,
    step,
)
from simulation.config import three_lanes
from simulation.lanes import nearest_lane, river_x
from simulation.movement import resolve
from tests.helpers import (
    BLUE_HERO,
    BLUE_TOWER,
    RED_BASE,
    RED_HERO,
    RED_TOWER,
    Order,
    Records,
    order,
    place,
    play,
    position,
    slipstep,
)


def distance(match: MatchState, a: int, b: int) -> float:
    return float(np.linalg.norm(position(match, a) - position(match, b)))


def test_heroes_walking_into_each_other_never_overlap(match: MatchState) -> None:
    place(match, BLUE_HERO, -1.0, 0.1)
    place(match, RED_HERO, 1.0, 0.0)
    for _ in range(60):
        play(match, 1, blue=order(move=(1, 0)), red=order(move=(-1, 0)))
        assert distance(match, BLUE_HERO, RED_HERO) >= 2 * match.config.hero.radius - 1e-9


def test_heroes_on_the_same_spot_separate_towards_their_own_sides(match: MatchState) -> None:
    place(match, BLUE_HERO, 0.0, 0.0)
    place(match, RED_HERO, 0.0, 0.0)
    play(match, 1)
    assert position(match, BLUE_HERO).tolist() == [-0.5, 0.0]
    assert position(match, RED_HERO).tolist() == [0.5, 0.0]


@pytest.mark.parametrize("building", [BLUE_TOWER, RED_TOWER, RED_BASE])
@pytest.mark.parametrize("aim", [(1.0, 0.0), (1.0, 0.05)])
def test_nobody_passes_through_a_building_even_while_dashing(
    match: MatchState, building: int, aim: tuple[float, float]
) -> None:
    unit = match.entities[building]
    touching = unit["radius"] + match.config.hero.radius
    place(match, BLUE_HERO, unit["x"] - touching - 1.0, 0.0)
    place(match, RED_HERO, 0.0, 7.0)
    for orders in ([slipstep(*aim)], [order(move=aim)] * 40):
        for blue in orders:
            play(match, 1, blue=blue)
            assert distance(match, BLUE_HERO, building) >= touching - 1e-9


def test_a_hero_slides_around_a_tower_it_walks_into_off_centre(match: MatchState) -> None:
    place(match, BLUE_HERO, 12.0, 0.2)
    play(match, 80, blue=order(move=(1, 0)))
    assert position(match, BLUE_HERO)[0] > match.config.tower_x + 1.5


def test_ruins_do_not_block_the_way(match: MatchState) -> None:
    match.entities["hp"][RED_TOWER] = 0.0
    place(match, BLUE_HERO, 12.0, 0.0)
    play(match, 40, blue=order(move=(1, 0)))
    assert position(match, BLUE_HERO)[0] == pytest.approx(19.0)


def test_a_dash_passes_through_the_enemy(match: MatchState) -> None:
    place(match, BLUE_HERO, -1.5, 0.0)
    place(match, RED_HERO, 0.0, 0.0)
    play(match, 5, blue=slipstep(1, 0))
    assert position(match, BLUE_HERO)[0] == pytest.approx(2.0)
    assert position(match, RED_HERO).tolist() == [0.0, 0.0]


def test_velocity_is_what_really_happened(match: MatchState) -> None:
    hero, speed = match.entities[BLUE_HERO], match.config.hero.move_speed
    play(match, 1, blue=order(move=(0, 1)))
    assert (hero["vx"], hero["vy"]) == pytest.approx((0.0, speed))
    place(match, BLUE_HERO, 9.0, match.config.half_width - match.config.hero.radius)
    play(match, 1, blue=order(move=(0, 1)))
    assert (hero["vx"], hero["vy"]) == (0.0, 0.0)


def crowd(match: MatchState, seed: int, pairs: int) -> Records:
    """Mirrored pairs of walking units packed into a small area, some exactly on top of others."""
    rng = np.random.default_rng(seed)
    units = np.zeros(2 * pairs, ENTITY)
    units["kind"], units["hp"], units["move_speed"] = Kind.HERO, 1.0, 1.0
    units["team"] = np.arange(2 * pairs) % 2
    x, y, radius = (
        rng.uniform(-1, 3, pairs),
        rng.uniform(-2, 2, pairs),
        rng.uniform(0.3, 0.6, pairs),
    )
    x[1], y[1] = x[0], y[0]
    for name, values in (("x", x), ("y", y)):
        units[name][1::2], units[name][0::2] = values, -values
    units["radius"][1::2] = units["radius"][0::2] = radius
    return units


@pytest.mark.parametrize("seed", range(5))
def test_a_crowd_spreads_out_and_stays_an_exact_mirror(match: MatchState, seed: int) -> None:
    units, rules = crowd(match, seed, pairs=12), rules_record(match.config)
    for _ in range(200):
        resolve(units, units["x"].copy(), units["y"].copy(), rules, 0)
        assert (units["x"][0::2] == -units["x"][1::2]).all()
        assert (units["y"][0::2] == -units["y"][1::2]).all()
    dx = units["x"][:, None] - units["x"][None, :]
    dy = units["y"][:, None] - units["y"][None, :]
    overlap = units["radius"][:, None] + units["radius"][None, :] - np.hypot(dx, dy)
    np.fill_diagonal(overlap, 0.0)
    assert overlap.max() < 0.02


def in_river(match: MatchState, slot: int) -> bool:
    x, y = position(match, slot)
    config, room = match.config, 1e-6
    on_bridge = abs(y) <= config.bridge - config.hero.radius + room
    return not on_bridge and abs(x - river_x(y)) < config.river + config.hero.radius - room


def test_the_river_is_the_same_for_both_sides() -> None:
    for y in np.linspace(0.0, 60.0, 5000):
        assert river_x(-y) == -river_x(y)


@pytest.mark.parametrize("start", [-3.0, 3.0])
@pytest.mark.parametrize("blue", [order(move=(0.5, 0.9)), slipstep(1, 0)])
def test_heroes_stop_at_the_river(match: MatchState, start: float, blue: Order) -> None:
    x, y, *_ = blue
    towards = -np.sign(start)
    mirrored = (x * towards, y, blue[2] * towards, *blue[3:])
    place(match, BLUE_HERO, start, 5.5)
    for _ in range(60):
        play(match, 1, blue=mirrored)
        assert not in_river(match, BLUE_HERO)
    assert np.sign(position(match, BLUE_HERO)[0] - river_x(5.5)) == np.sign(start)


@pytest.mark.parametrize("y", [-7.0, -4.5, 4.5, 7.0])
def test_whoever_walks_against_the_bank_finds_the_bridge(match: MatchState, y: float) -> None:
    place(match, BLUE_HERO, -5.0, y)
    speed = match.config.hero.move_speed / 20
    for _ in range(100):  # 5 seconds, for 10 units across and at most 3.5 along the bank
        before = position(match, BLUE_HERO)
        play(match, 1, blue=order(move=(1, 0)))
        assert not in_river(match, BLUE_HERO)
        assert np.hypot(*(position(match, BLUE_HERO) - before)) < 1.2 * speed
    assert position(match, BLUE_HERO)[0] > 4.0


def test_heroes_cross_the_river_on_the_lane_and_cannot_leave_it_there(match: MatchState) -> None:
    place(match, BLUE_HERO, -4.0, 0.0)
    play(match, 24, blue=order(move=(1, 0)))
    assert abs(position(match, BLUE_HERO)[0]) < 0.5
    play(match, 40, blue=order(move=(0, 1)))
    edge = match.config.bridge - match.config.hero.radius
    assert position(match, BLUE_HERO)[1] == pytest.approx(edge)
    play(match, 24, blue=order(move=(1, 0)))
    assert position(match, BLUE_HERO)[0] > 3.0


@pytest.mark.parametrize("heroes", [1, 5])
def test_nobody_is_thrown_across_the_river(heroes: int) -> None:
    """Random walks, dashes and pushes around the river: never in it, and never a sudden jump."""
    large = three_lanes(heroes) if heroes > 1 else MatchConfig()
    config = replace(large, melee_per_wave=0, ranged_per_wave=0)
    match, rng = new_match(config, 0), np.random.default_rng(0)
    units, count = match.entities, 2 * heroes
    units["x"][:count], units["y"][:count] = rng.uniform(-6, 6, count), rng.uniform(-7, 7, count)
    commands = np.zeros(count, COMMAND)
    for tick in range(3000):
        units["mana"][:count], units["hp"][:count] = 300.0, units["max_hp"][:count]
        if tick % 15 == 0:
            commands["move_x"], commands["move_y"] = rng.uniform(-1, 1, (2, count))
            commands["move_x"] -= units["x"][:count] / 8.0  # stay near the river
        commands["aim_x"], commands["aim_y"] = rng.uniform(-1, 1, (2, count))
        commands["action"] = np.where(rng.random(count) < 0.05, Action.ABILITY_2, Action.NONE)
        before = np.array([units["x"][:count], units["y"][:count]])
        step(match, commands)
        after = np.array([units["x"][:count], units["y"][:count]])
        assert np.hypot(*(after - before)).max() < 2.0 or tick == 0
        lane = np.array([nearest_lane(y, match.rules) for y in after[1]])
        off = np.abs(after[1] - lane) > config.bridge - units["radius"][:count] + 1e-6
        middle = np.array([river_x(y) for y in after[1]])
        dry = np.abs(after[0] - middle) >= config.river + units["radius"][:count] - 1e-6
        assert (dry | ~off).all()
