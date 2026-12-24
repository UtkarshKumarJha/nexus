import numpy as np
import numpy.typing as npt
import pytest

from simulation import (
    COMMAND,
    ENTITY,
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

BLUE_HERO, RED_HERO = 0, 1
BLUE_BASE, RED_BASE = 4, 5


def move(
    blue: tuple[float, float] = (0, 0), red: tuple[float, float] = (0, 0)
) -> npt.NDArray[np.void]:
    commands = np.zeros(2, COMMAND)
    commands["move_x"], commands["move_y"] = (blue[0], red[0]), (blue[1], red[1])
    return commands


@pytest.fixture
def match() -> MatchState:
    return new_match(MatchConfig(), seed=0)


def position(state: MatchState, slot: int) -> npt.NDArray[np.float64]:
    return np.array([state.entities["x"][slot], state.entities["y"][slot]])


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
    before = position(match, BLUE_HERO)
    for _ in range(TICKS_PER_SECOND):
        step(match, move(blue=(1, 0)))
    np.testing.assert_allclose(
        position(match, BLUE_HERO) - before, [match.config.hero.move_speed, 0.0], atol=1e-9
    )


@pytest.mark.parametrize(
    ("command", "fraction_of_speed"), [((1, 1), 1.0), ((30, -40), 1.0), ((0.3, 0.4), 0.5)]
)
def test_long_moves_are_capped_and_short_ones_are_slower(
    match: MatchState, command: tuple[float, float], fraction_of_speed: float
) -> None:
    before = position(match, BLUE_HERO)
    step(match, move(blue=command))
    travelled = np.linalg.norm(position(match, BLUE_HERO) - before)
    full_step = match.config.hero.move_speed / TICKS_PER_SECOND
    assert travelled == pytest.approx(full_step * fraction_of_speed)


def test_heroes_stop_at_the_map_edge(match: MatchState) -> None:
    for _ in range(20 * TICKS_PER_SECOND):
        step(match, move(blue=(-1, -1), red=(1, 1)))
    config = match.config
    corner = np.array([config.half_length, config.half_width]) - config.hero.radius
    assert position(match, BLUE_HERO).tolist() == (-corner).tolist()
    assert position(match, RED_HERO).tolist() == corner.tolist()


def test_only_living_heroes_move(match: MatchState) -> None:
    match.entities["hp"][BLUE_HERO] = 0.0
    before = match.entities.copy()
    step(match, move(blue=(1, 0), red=(-1, 0)))
    moved = (match.entities["x"] != before["x"]) | (match.entities["y"] != before["y"])
    assert moved.tolist() == [False, True, False, False, False, False]


def test_neither_side_has_an_advantage(match: MatchState) -> None:
    """Mirrored commands must give exactly mirrored games, with no tolerance."""
    rng = np.random.default_rng(3)
    for _ in range(500):
        x, y = rng.uniform(-1.5, 1.5, 2)
        step(match, move(blue=(x, y), red=(-x, -y)))
        blue, red = match.entities[0::2], match.entities[1::2]
        assert (blue["x"] == -red["x"]).all() and (blue["y"] == -red["y"]).all()


def test_time_limit_is_a_draw_on_the_exact_tick() -> None:
    match = new_match(MatchConfig(time_limit=0.5), seed=0)
    for _ in range(9):
        step(match, move())
    assert match.outcome == Outcome.ONGOING
    step(match, move())
    assert (match.tick, match.outcome) == (10, Outcome.DRAW)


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
    step(match, move())
    assert match.outcome is outcome
    with pytest.raises(RuntimeError, match="over"):
        step(match, move())


def test_bad_commands_raise_and_change_nothing(match: MatchState) -> None:
    before = state_hash(match)
    unsupported = move(blue=(1, 0))
    unsupported["action"][RED_HERO] = Action.ATTACK
    with pytest.raises(NotImplementedError):
        step(match, unsupported)
    for bad in (
        move(blue=(1, 0), red=(np.nan, 0)),
        move(blue=(1, 0), red=(0, np.inf)),
        np.zeros(3, COMMAND),
        np.zeros(2, ENTITY),
    ):
        with pytest.raises(ValueError):
            step(match, bad)
    assert state_hash(match) == before


def test_records_have_no_padding_that_could_corrupt_hashes() -> None:
    for record in (ENTITY, COMMAND):
        assert record.fields is not None
        assert record.itemsize == sum(dtype.itemsize for dtype, *_ in record.fields.values())
