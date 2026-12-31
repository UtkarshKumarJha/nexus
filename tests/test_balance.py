import numpy as np

from simulation import MatchConfig
from simulation.config import HEROES, MAPS
from simulation.contracts import ITEMS
from training.balance import fit, played_by, results, worth_of_items
from training.lane import Lane
from training.vector import Matches, Player


def test_a_fit_finds_what_each_hero_adds() -> None:
    rng = np.random.default_rng(0)
    more = rng.integers(-2, 3, (4000, 3)).astype(float)
    won = 0.10 * more[:, 0] - 0.05 * more[:, 2] + rng.normal(0.0, 0.1, 4000)
    found, error = fit(more, won)
    assert np.abs(found - [0.10, 0.0, -0.05]).max() < 0.01 > error.max()


def test_an_item_is_worth_what_it_adds_to_an_average_one() -> None:
    rng = np.random.default_rng(0)
    items = np.zeros((4000, ITEMS), np.int64)
    for row in items:
        row[rng.permutation(ITEMS)[:4]] = 1
    won = (rng.random(4000) < 0.4 + 0.2 * items[:, 2]).astype(float)
    worth, _ = worth_of_items(won, items)
    assert worth.argmax() == 2 and 0.1 < worth[2] < 0.25


def test_bots_and_agents_play_the_heroes_they_are_given() -> None:
    game = MatchConfig(time_limit=20.0, roster=("willow",), red_roster=("bastion",))
    won, heroes, items, ticks = results([game] * 3, seed=0)
    assert (heroes == [HEROES["willow"], HEROES["bastion"]]).all()
    assert (items.sum(axis=2) == game.item_slots).all() and (ticks == 400).all()
    lane = MAPS["lane"](2)
    agent = Lane(Matches([(Player.LEARNER, Player.IDLE)], 0, lane)).new_policy(hidden=8).player()
    short = MatchConfig(heroes_per_team=2, time_limit=10.0)
    won, heroes, _, ticks = played_by(agent, short, 8, seed=0)
    assert set(heroes.ravel().tolist()) == set(HEROES.values())  # drawn by chance
    assert (heroes[:, 0::2] != heroes[:, 1::2]).any()  # the teams differ
    assert (ticks == 200).all() and ((0.0 <= won) & (won <= 1.0)).all()
