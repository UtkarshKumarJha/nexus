import numpy as np
import pytest

from simulation import (
    COMMAND,
    ENTITY,
    EVENT,
    PROJECTILE,
    TICKS_PER_SECOND,
    Action,
    Kind,
    MatchConfig,
    MatchState,
    Outcome,
    Team,
    new_match,
    state_hash,
    step,
)
from tests.helpers import (
    BLUE_BASE,
    BLUE_HERO,
    BLUE_TOWER,
    RED_BASE,
    RED_HERO,
    RED_TOWER,
    Records,
    order,
    orders,
    place,
    play,
    position,
)


def test_match_starts_with_heroes_first_and_everyone_at_full_strength(match: MatchState) -> None:
    units = match.entities
    assert units["kind"].tolist() == [Kind.HERO] * 2 + [Kind.TOWER] * 2 + [Kind.BASE] * 2
    assert units["team"].tolist() == [Team.BLUE, Team.RED] * 3
    assert (units["hp"] == units["max_hp"]).all() and (units["hp"] > 0).all()
    assert (units["mana"] == units["max_mana"]).all()
    assert (match.tick, match.outcome) == (0, Outcome.ONGOING)


def test_seed_decides_the_starting_positions() -> None:
    config = MatchConfig()
    assert state_hash(new_match(config, 1)) == state_hash(new_match(config, 1))
    assert state_hash(new_match(config, 1)) != state_hash(new_match(config, 2))


def test_hero_covers_its_move_speed_in_one_second(match: MatchState) -> None:
    place(match, BLUE_HERO, -10.0, 0.0)  # nothing in the way
    before = position(match, BLUE_HERO)
    play(match, TICKS_PER_SECOND, blue=order(move=(1, 0)))
    np.testing.assert_allclose(
        position(match, BLUE_HERO) - before, [match.config.hero.move_speed, 0.0], atol=1e-9
    )


@pytest.mark.parametrize(
    ("move", "fraction_of_speed"), [((1, 1), 1.0), ((30, -40), 1.0), ((0.3, 0.4), 0.5)]
)
def test_long_moves_are_capped_and_short_ones_are_slower(
    match: MatchState, move: tuple[float, float], fraction_of_speed: float
) -> None:
    before = position(match, BLUE_HERO)
    step(match, orders(blue=order(move=move)))
    travelled = np.linalg.norm(position(match, BLUE_HERO) - before)
    full_step = match.config.hero.move_speed / TICKS_PER_SECOND
    assert travelled == pytest.approx(full_step * fraction_of_speed)


def test_heroes_stop_at_the_map_edge(match: MatchState) -> None:
    play(match, 20 * TICKS_PER_SECOND, blue=order(move=(-1, -1)), red=order(move=(1, 1)))
    config = match.config
    corner = np.array([config.half_length, config.half_width]) - config.hero.radius
    assert position(match, BLUE_HERO).tolist() == (-corner).tolist()
    assert position(match, RED_HERO).tolist() == corner.tolist()


def test_only_heroes_walk(match: MatchState) -> None:
    before = match.entities.copy()
    step(match, orders(blue=order(move=(1, 0)), red=order(move=(-1, 0))))
    moved = (match.entities["x"] != before["x"]) | (match.entities["y"] != before["y"])
    assert moved.tolist() == [True, True, False, False, False, False]


MIRRORED = {"x", "y", "vx", "vy", "dash_x", "dash_y", "home_x", "home_y", "lane", "lane_y"}
MIRRORED |= {"ultimate_x", "ultimate_y"}


def assert_exact_mirror(units: Records) -> None:
    blue, red = units[0::2], units[1::2]
    for name in ENTITY.names or ():
        if name in MIRRORED:
            assert (blue[name] == -red[name]).all(), name
        elif name in ("target", "cracked_by", "shield_by"):
            assert (blue[name] == np.where(red[name] < 0, -1, red[name] ^ 1)).all()
        elif name != "team":
            assert (blue[name] == red[name]).all(), name


@pytest.mark.parametrize("seed", range(3))
def test_neither_side_has_an_advantage(seed: int) -> None:
    """Mirrored orders must give exactly mirrored games, with no tolerance."""
    lane, rng = new_match(MatchConfig(), seed), np.random.default_rng(seed)
    while lane.outcome == Outcome.ONGOING:
        # A pull towards the middle makes them meet and fight.
        x, y = rng.uniform(-1.0, 1.5), rng.uniform(-1.5, 1.5)
        action, target = Action(int(rng.integers(4))), int(rng.integers(len(lane.entities)))
        step(
            lane,
            orders(
                blue=order(move=(x, y), action=action, target=target, aim=(x, y)),
                red=order(move=(-x, -y), action=action, target=target ^ 1, aim=(-x, -y)),
            ),
        )
        assert_exact_mirror(lane.entities)
    assert lane.outcome is Outcome.DRAW


@pytest.mark.parametrize(
    ("damage", "outcome"),
    [
        ({}, Outcome.DRAW),
        ({BLUE_TOWER: 1.0}, Outcome.RED_WIN),
        ({BLUE_TOWER: 300.0, RED_TOWER: 301.0}, Outcome.BLUE_WIN),
        ({BLUE_TOWER: 300.0, RED_TOWER: 1000.0, RED_BASE: 5.0}, Outcome.BLUE_WIN),
        ({0: 100.0}, Outcome.DRAW),  # only buildings count
    ],
)
def test_when_time_runs_out_the_healthier_buildings_win(
    damage: dict[int, float], outcome: Outcome
) -> None:
    match = new_match(MatchConfig(time_limit=0.5), seed=0)
    for slot, amount in damage.items():
        match.entities["hp"][slot] -= amount
    play(match, 9)
    assert match.outcome == Outcome.ONGOING
    play(match, 1)
    assert (match.tick, match.outcome) == (10, outcome)


@pytest.mark.parametrize(
    ("destroyed", "outcome"),
    [
        ([RED_BASE], Outcome.BLUE_WIN),
        ([BLUE_BASE], Outcome.RED_WIN),
        ([BLUE_BASE, RED_BASE], Outcome.DRAW),
    ],
)
def test_losing_the_base_ends_the_match(
    match: MatchState, destroyed: list[int], outcome: Outcome
) -> None:
    match.entities["hp"][destroyed] = 0.0
    play(match, 1)
    assert match.outcome is outcome
    with pytest.raises(RuntimeError, match="over"):
        play(match, 1)


def test_malformed_commands_raise_and_change_nothing(match: MatchState) -> None:
    before = state_hash(match)
    walk = order(move=(1, 0))
    for bad in (
        orders(blue=walk, red=order(move=(np.nan, 0))),
        orders(blue=walk, red=order(move=(0, np.inf))),
        orders(blue=walk, red=order(aim=(np.nan, 0))),
        orders(blue=walk, red=order(action=Action.ATTACK, target=-1)),
        orders(blue=walk, red=order(action=Action.ATTACK, target=len(match.entities))),
        orders(blue=walk, red=order(action=99)),  # type: ignore[arg-type]
        np.zeros(3, COMMAND),
        np.zeros(2, ENTITY),
    ):
        with pytest.raises(ValueError):
            step(match, bad)
    assert state_hash(match) == before


def test_records_have_no_padding_that_could_corrupt_hashes() -> None:
    for record in (ENTITY, COMMAND, EVENT, PROJECTILE):
        assert record.fields is not None
        assert record.itemsize == sum(dtype.itemsize for dtype, *_ in record.fields.values())
