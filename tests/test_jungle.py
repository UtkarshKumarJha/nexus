"""Creatures between the lanes: they fight back, give up, return, and strengthen a team."""

from dataclasses import replace

import numpy as np
import pytest

from agents.arena import play_match
from agents.scripted import hunter
from environment.observation import LIMIT, feature_names, observation, row_names
from environment.parallel import NexusLane
from environment.seat import Seat
from simulation import COMMAND, Action, Kind, MatchConfig, MatchState, Outcome, new_match, step
from simulation.combat import who_killed
from simulation.config import three_lanes
from simulation.contracts import NEUTRAL
from tests.helpers import Order, attack, lance, order, place
from tests.test_match import assert_exact_mirror

QUIET = replace(three_lanes(2), waves_at_once=0, roster=("kestrel",))
BLUE, RED, ALLY = 0, 1, 2


@pytest.fixture
def jungle() -> MatchState:
    return new_match(QUIET, seed=0)


def slots(match: MatchState, kind: Kind) -> list[int]:
    return [int(slot) for slot in np.flatnonzero(match.entities["kind"] == kind)]


def play(match: MatchState, ticks: int, **given: Order) -> None:
    commands = np.array([given.get(name, order()) for name in ("a", "b", "c", "d")], COMMAND)
    for _ in range(ticks):
        step(match, commands)


def test_creatures_live_in_mirrored_pairs_and_leave_everyone_alone(jungle: MatchState) -> None:
    camps, wardens = slots(jungle, Kind.CAMP), slots(jungle, Kind.WARDEN)
    assert (len(camps), len(wardens)) == (4, 2)
    assert_exact_mirror(jungle.entities)
    place(jungle, BLUE, *home(jungle, camps[0]))
    play(jungle, 100)
    assert jungle.entities["hp"][BLUE] == 600.0
    assert (jungle.entities["hp"][camps] == 700.0).all()
    assert (jungle.entities["hp"][wardens] == 0.0).all()  # they appear after two minutes


def home(match: MatchState, slot: int) -> tuple[float, float]:
    return float(match.entities["home_x"][slot]), float(match.entities["home_y"][slot])


def test_a_camp_fights_back_and_gives_its_experience_to_the_team_that_defeats_it(
    jungle: MatchState,
) -> None:
    units, camp = jungle.entities, slots(jungle, Kind.CAMP)[0]
    x, y = home(jungle, camp)
    place(jungle, BLUE, x - 3.0, y)
    place(jungle, ALLY, x - 3.0, y + 2.0)
    place(jungle, RED, x + 9.0, y)  # near enough to earn, but it did not help
    play(jungle, 60, a=attack(camp), c=attack(camp))
    assert units["hp"][BLUE] < 600.0 or units["hp"][ALLY] < 600.0
    play(jungle, 90, a=attack(camp), c=attack(camp))
    assert units["hp"][camp] == 0.0
    assert units["experience"][[BLUE, ALLY, RED]].tolist() == [40.0, 40.0, 0.0]
    play(jungle, 60 * 20)
    assert units["hp"][camp] == 700.0
    assert (units["x"][camp], units["y"][camp]) == (x, y)


def test_a_creature_gives_up_a_long_chase_goes_home_and_recovers(jungle: MatchState) -> None:
    units, camp = jungle.entities, slots(jungle, Kind.CAMP)[0]
    x, y = home(jungle, camp)
    place(jungle, BLUE, x - 4.0, y)
    play(jungle, 1, a=attack(camp))
    assert units["target"][camp] == BLUE
    farthest = 0.0
    for _ in range(200):
        play(jungle, 1, a=order(move=(-1.0, 0.0)))
        farthest = max(farthest, abs(units["x"][camp] - x))
    assert 5.5 < farthest < 6.5
    play(jungle, 100)
    assert units["target"][camp] == -1
    assert units["hp"][camp] == 700.0
    assert (units["x"][camp], units["y"][camp]) == pytest.approx((x, y))


def test_a_defeated_warden_strengthens_every_hero_of_the_winners_for_a_while(
    jungle: MatchState,
) -> None:
    units, warden = jungle.entities, slots(jungle, Kind.WARDEN)[0]
    play(jungle, 2400)
    assert units["hp"][warden] == 0.0
    play(jungle, 1)
    assert units["hp"][warden] == 2500.0
    units["hp"][warden] = 1.0
    x, y = home(jungle, warden)
    place(jungle, BLUE, x - 4.0, y)
    play(jungle, 1, a=attack(warden))
    assert (units["strong_until"][[BLUE, ALLY, RED]] > jungle.tick).tolist() == [True, True, False]
    place(jungle, ALLY, 0.0, 0.0)
    place(jungle, RED, 4.0, 0.0)
    units["attack_damage"][ALLY] = 60.0
    before = units["hp"][RED]
    play(jungle, 1, c=attack(RED))
    assert units["hp"][RED] == before - 75.0
    view = seen(jungle, ALLY)
    assert view["self.strong"] == view["ally.hero_0.strong"] > 0.9
    assert view["enemy.hero_0.strong"] == 0.0
    play(jungle, 60 * 20)
    assert (units["strong_until"] <= jungle.tick).all()


def test_a_tie_for_the_last_hit_goes_to_nobody() -> None:
    first = np.array([4, 5, -1])
    assert who_killed(np.array([55.0, 55.0, 0.0]), first) == -1
    assert who_killed(np.array([55.0, 60.0, 0.0]), first) == 5
    assert who_killed(np.array([0.0, 0.0, 35.0]), np.array([-1, -1, 30])) == 30


def test_a_lance_stops_at_a_creature_and_minions_ignore_it(jungle: MatchState) -> None:
    units, camp = jungle.entities, slots(jungle, Kind.CAMP)[0]
    x, y = home(jungle, camp)
    place(jungle, BLUE, x - 5.0, y)
    play(jungle, 1, a=lance(1.0, 0.0))
    play(jungle, 10)
    assert units["hp"][camp] == 700.0 - 130.0
    crowded = new_match(replace(three_lanes(2), lane_gap=8.0), seed=0)
    camps = slots(crowded, Kind.CAMP)
    play(crowded, 1200)
    assert (crowded.entities["hp"][camps] == 700.0).all()


def seen(match: MatchState, slot: int) -> dict[str, float]:
    values = observation(match.entities, match.projectiles, match.rules, match.tick, slot)
    return dict(zip(feature_names(match.entities, slot), values.tolist(), strict=True))


def test_agents_see_and_target_the_nearest_creatures_but_only_with_a_jungle(
    jungle: MatchState,
) -> None:
    camp = slots(jungle, Kind.CAMP)[1]
    x, y = home(jungle, camp)
    place(jungle, BLUE, x - 3.0, y)
    assert seen(jungle, BLUE)["enemy.creature_0.dx"] == pytest.approx(3.0 / 15.0)
    seat, row = Seat(jungle, BLUE), row_names(jungle.entities, BLUE, 1).index("creature_0")
    view, command = seat.look(jungle), np.zeros(1, COMMAND)[0]
    assert view.targets[Action.ATTACK, row]
    assert view.targets[Action.ABILITY_1, row]
    seat.order(jungle, (0, Action.ATTACK, row), command)
    assert command["target"] == camp
    lane = new_match(MatchConfig(), seed=0).entities
    assert not any("creature" in name or "strong" in name for name in feature_names(lane))


def test_teams_stay_exact_mirrors_and_values_stay_bounded_in_the_jungle() -> None:
    match, rng = new_match(three_lanes(3), seed=2), np.random.default_rng(2)
    units, commands = match.entities, np.zeros(6, COMMAND)
    creatures = np.flatnonzero(units["team"] == NEUTRAL)
    while match.outcome is Outcome.ONGOING and match.tick < 6000:
        for slot in range(0, 6, 2):  # walk from creature to creature and fight
            if match.tick % 200 == 0:
                goal = creatures[rng.integers(len(creatures))]
            x, y = (
                units["home_x"][goal] - units["x"][slot],
                units["home_y"][goal] - units["y"][slot],
            )
            action = int(rng.integers(4))
            commands[slot] = (x, y, x, y, action, goal)
            commands[slot + 1] = (-x, -y, -x, -y, action, goal ^ 1)
        step(match, commands)
        assert_exact_mirror(units)
        if match.tick % 50 == 0:
            views = [Seat(match, slot).look(match).observation for slot in range(2)]
            assert (views[0] == views[1]).all()
            assert np.abs(views[0]).max() <= LIMIT
    assert units["level"][:6].max() > 1


def test_the_environment_accepts_the_large_map() -> None:
    env = NexusLane(replace(three_lanes(2), time_limit=10.0))
    views, _ = env.reset(seed=0)
    assert all(env.observation_space(a).contains(view) for a, view in views.items())
    assert play_match(hunter, hunter, 0, three_lanes(2)).outcome is not Outcome.ONGOING
