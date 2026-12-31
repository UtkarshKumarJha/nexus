"""How strong heroes and items are, measured with bots.

    uv run python -m training.balance
    uv run python -m training.balance --heroes 3 --map three-lanes
    uv run python -m training.balance --agent RUN

Bots play every hero with the same plan, so they show large differences and hide small ones. Each
bot buys four items by chance. That way an item is not more common among heroes who win anyway, and
the difference between matches with and without it is what the item does.

An agent plays both teams itself. It should have learned with `--mixed`, or it only knows some of
the heroes. It buys what it likes, so for items only that is counted.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import numba
import numpy as np
import numpy.typing as npt
import torch
from numba import njit

from agents.actor import Actor, load_actor
from agents.checkpoints import find_checkpoint
from agents.scripted import archer, noise
from simulation import COMMAND, DECISION_TICKS, EVENT, MatchConfig, Outcome, new_match
from simulation.config import HEROES, MAPS, to_ticks
from simulation.contracts import ITEMS, Action, Item, Records
from simulation.items import can_buy, owns
from simulation.kernel import advance
from simulation.match import MAX_EVENTS
from training.lane import Lane
from training.telemetry import TICKS
from training.vector import Matches, Player

type Floats = npt.NDArray[np.float64]
type Whole = npt.NDArray[np.int64]


@njit(cache=True, nogil=True)
def play_out(
    units: Records, projectiles: Records, wave: Records, rules: Records, seed: int, heroes: int
) -> tuple[Outcome, int]:
    """Play a match between bots to its end. Returns the outcome and the tick."""
    commands, events = np.zeros(heroes, COMMAND), np.zeros(MAX_EVENTS, EVENT)
    outcome, tick = Outcome.ONGOING, 0
    while outcome == Outcome.ONGOING:
        if tick % DECISION_TICKS == 0:
            for slot in range(heroes):
                archer(units, rules[0], tick, slot, seed, commands[slot])
                shop_by_chance(units[slot], rules[0], slot, seed, commands[slot])
        outcome, _ = advance(units, projectiles, wave, commands, events, rules[0], tick)
        tick += 1
    return outcome, tick


@njit(cache=True)
def shop_by_chance(me: np.void, rules: np.void, slot: int, seed: int, command: np.void) -> None:
    """Buy in an order that is different for every hero in every match."""
    if command["action"] == Action.BUY:
        command["action"] = Action.NONE
    wanted = -1
    for item in np.argsort(wishes(seed, slot)):
        if not owns(me, item):
            wanted = item
            break
    if wanted >= 0 and can_buy(me, wanted, rules):
        command["action"], command["target"] = Action.BUY, wanted


def played_by(
    agent: Actor, config: MatchConfig, matches: int, seed: int
) -> tuple[Floats, Whole, Whole, Whole]:
    """The same as `results`, for an agent against itself, with the items that it bought."""
    both = [(Player.LEARNER, Player.LEARNER)] * matches
    lane = Lane(Matches(both, seed, config, mixed=True))
    torch.manual_seed(seed)
    m, seats = lane.matches, np.arange(lane.seats.size)
    decisions, over = np.zeros((*lane.seats.shape, 3), np.int64), np.zeros(matches, np.bool_)
    won, ticks = np.zeros(matches), np.zeros(matches, np.int64)
    heroes = m.entities["hero"][:, : lane.seats.shape[1]].copy()
    owned = np.zeros((*heroes.shape, ITEMS), np.int64)
    while not over.all():  # only the first match of each row counts
        lane.decide(agent, seats, decisions)
        items = m.entities["items"][:, : heroes.shape[1], None] >> np.arange(ITEMS) & 1
        owned[~over] = items[~over]
        ended = lane.play(decisions) & ~over
        won[ended] = (m.outcomes == Outcome.BLUE_WIN)[ended] + 0.5 * (m.outcomes == Outcome.DRAW)[
            ended
        ]
        ticks[ended] = m.final_stats[ended, 0, TICKS]
        over |= ended
    return won, heroes, owned, ticks


@njit(cache=True)
def wishes(seed: int, slot: int) -> Floats:
    """A number for each item. The hero buys the one with the lowest first."""
    return np.array([noise(seed, 1, slot, 50 + item) for item in range(ITEMS)])


def results(
    games: list[MatchConfig], seed: int, threads: int = 1
) -> tuple[Floats, Whole, Whole, Whole]:
    """For each match: how much blue won (1, 0.5 or 0), every hero, the items it wants, ticks.

    What a hero owns at the end would tell more about how well it did than about the items.
    """
    won, ticks = np.zeros(len(games)), np.zeros(len(games), np.int64)
    seats = 2 * games[0].heroes_per_team
    heroes = np.zeros((len(games), seats), np.int64)
    items = np.zeros((len(games), seats, ITEMS), np.int64)

    def play(i: int) -> None:
        match = new_match(games[i], seed + i)
        units, rules = match.entities, np.array([match.rules])
        outcome, ticks[i] = play_out(units, match.projectiles, match.wave, rules, seed + i, seats)
        won[i] = {Outcome.BLUE_WIN: 1.0, Outcome.DRAW: 0.5}.get(Outcome(outcome), 0.0)
        heroes[i] = units["hero"][:seats]
        for slot in range(seats):
            items[i, slot, np.argsort(wishes(seed + i, slot))[: games[i].item_slots]] = 1

    with ThreadPoolExecutor(threads) as pool:
        list(pool.map(play, range(len(games))))
    return won, heroes, items, ticks


def fit(table: Floats, won: Floats) -> tuple[Floats, Floats]:
    """What each column adds to the share of matches won, and the 95% error of that."""
    more: Floats = np.linalg.lstsq(table, won, rcond=None)[0]
    left = (won - table @ more).var()
    return more, 1.96 * np.sqrt(np.diag(np.linalg.pinv(table.T @ table) * left))


def worth_of_items(won: Floats, items: Whole) -> tuple[Floats, Floats]:
    """How much more often a hero wins with each item, instead of an average one."""
    return fit(items - items.mean(axis=1, keepdims=True), won - won.mean())


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure how strong heroes and items are.")
    parser.add_argument("--matches", type=int, default=3000)
    parser.add_argument("--heroes", type=int, default=1, help="in each team, drawn by chance")
    parser.add_argument("--map", choices=MAPS, default="lane")
    parser.add_argument("--seed", type=int, default=2 * 10**9)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--agent", help="a run whose agent plays, instead of bots")
    given = parser.parse_args()
    luck, names = np.random.default_rng(given.seed), [*HEROES]
    drawn = luck.integers(len(names), size=(given.matches, 2, given.heroes))
    blue, red = (
        [tuple(names[hero] for hero in team) for team in drawn[:, side]] for side in (0, 1)
    )
    game = MAPS[given.map](given.heroes)
    if given.agent:
        numba.set_num_threads(min(given.threads, numba.get_num_threads()))
        agent = load_actor(find_checkpoint(given.agent))
        won, heroes, items, ticks = played_by(agent, game, given.matches, given.seed)
    else:
        games = [replace(game, roster=b, red_roster=r) for b, r in zip(blue, red, strict=True)]
        won, heroes, items, ticks = results(games, given.seed, given.threads)
    limit = to_ticks(game.time_limit)
    print(
        f"{given.matches} matches {given.heroes}v{given.heroes} on {given.map}: a base fell in",
        end="",
    )
    print(f" {(ticks < limit).mean():.0%}, blue won {won.mean():.1%}")

    if given.heroes == 1:
        print("\nwin rate of the hero in the row against the one in the column")
        print(f"{'':<10}" + "".join(f"{name:>10}" for name in names))
        for me, name in enumerate(names):
            shares = []
            for other in range(len(names)):
                as_blue = won[(heroes[:, 0] == me) & (heroes[:, 1] == other)]
                as_red = 1.0 - won[(heroes[:, 1] == me) & (heroes[:, 0] == other)]
                shares.append(np.concatenate([as_blue, as_red]).mean())
            print(f"{name:<10}" + "".join(f"{share:>10.1%}" for share in shares))
    many = np.stack([(heroes == hero) @ np.tile([1.0, -1.0], given.heroes) for hero in range(3)], 1)
    more, error = fit(many, won - 0.5)
    print("\nhow much more often a team wins with one more of this hero, instead of an average one")
    print(
        "".join(f"{n:>12} {m:+.1%} +- {e:.1%}" for n, m, e in zip(names, more, error, strict=True))
    )

    if given.agent:
        print("\nhow many of these heroes had this item at the end")
    else:
        print("\nhow much more often a hero wins with this item, instead of an average one")
    print(f"{'':<10}" + "".join(f"{item.name.lower():>12}" for item in Item) + "     +-")
    of_seat = np.where(np.arange(heroes.shape[1]) % 2 == 0, won[:, None], 1.0 - won[:, None])
    for me, name in enumerate(names):
        mine = heroes == me
        if given.agent:
            shares = items[mine].mean(axis=0)
            print(f"{name:<10}" + "".join(f"{share:>12.0%}" for share in shares))
            continue
        gain, error = worth_of_items(of_seat[mine], items[mine])
        print(f"{name:<10}" + "".join(f"{g:>+12.1%}" for g in gain) + f"  {error.mean():.1%}")


if __name__ == "__main__":
    main()
