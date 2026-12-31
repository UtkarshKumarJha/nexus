"""Play an agent against fixed opponents and report what really happened.

    uv run python -m training.evaluate first          # the newest checkpoint in runs/first
    uv run python -m training.evaluate first@300      # an earlier one
    uv run python -m training.evaluate pusher         # a scripted bot, as a yardstick

Every match is played once from start to end, half of them on each side, with seeds that no
training run uses. The agent samples from its policy: nothing in the game is random after the
start, so always taking the best choice would replay nearly the same match.
"""

import argparse
import json
import math
from typing import Any

import numba
import numpy as np
import torch

from agents.actor import Actor, load_actor
from agents.checkpoints import find_checkpoint
from environment.observation import ALLY, feature_names
from simulation import MatchConfig, Outcome, Team, new_match
from simulation.config import MAPS, TICKS_PER_SECOND, to_ticks
from training.lane import Lane
from training.run import THREADS
from training.telemetry import STATS, TICKS
from training.vector import Matches, Player

type Contestant = Actor | Player

SEED = 10**9  # training seeds are far below
BOTS = (Player.IDLE, Player.RANDOM, Player.PUSHER, Player.HUNTER)


def evaluate(
    who: Contestant,
    opponent: Contestant,
    matches: int = 200,
    seed: int = SEED,
    game: MatchConfig | None = None,
    mixed: bool = False,
) -> dict[str, float]:
    """Results of `who` over whole matches against `opponent`, and the habits of its heroes.

    With `mixed`, the heroes of every match are drawn by chance, as `training.run --mixed` does.
    """
    me = Player.LEARNER if isinstance(who, Actor) else who
    other = Player.PAST if isinstance(opponent, Actor) else opponent
    teams = np.arange(matches) % 2
    lane = Lane(
        Matches(
            [(me, other) if team == 0 else (other, me) for team in teams], seed, game, mixed=mixed
        ),
        rivals={0: opponent} if isinstance(opponent, Actor) else {},
    )
    torch.manual_seed(seed)
    decisions, mine = np.zeros((*lane.seats.shape, 3), np.int64), np.flatnonzero(lane.seats)
    outcomes = np.full(matches, Outcome.ONGOING)
    stats = np.zeros((matches, len(STATS)))
    while (outcomes == Outcome.ONGOING).any():
        if isinstance(who, Actor):
            lane.decide(who, mine, decisions)
        lane.play(decisions)
        ended = (outcomes == Outcome.ONGOING) & (lane.matches.outcomes != Outcome.ONGOING)
        outcomes[ended] = lane.matches.outcomes[ended]  # only the first match of each row counts
        by_team = lane.matches.final_stats.reshape(matches, -1, len(Team), len(STATS)).mean(axis=1)
        stats[ended] = by_team[ended, teams[ended]]
    won = outcomes == np.where(teams == 0, Outcome.BLUE_WIN, Outcome.RED_WIN)
    in_time = stats[:, TICKS] < to_ticks(lane.matches.config.time_limit)
    return summary(won, outcomes == Outcome.DRAW, in_time, stats)


def contestant(name: str) -> Contestant:
    """A scripted bot, or the agent in `run` or `run@update`."""
    if name.upper() in Player.__members__:
        return Player[name.upper()]
    return load_actor(find_checkpoint(name))


def blinded(agent: Actor, game: MatchConfig) -> Actor:
    """The same agent, but it always sees what it sees when all of its teammates have fallen."""
    names = feature_names(new_match(game, 0).entities)
    seen = tuple(f".{part}" for part in ALLY)
    mates = [i for i, n in enumerate(names) if n.startswith("ally.hero_") and n.endswith(seen)]
    weights = agent.weights[0].copy()  # (agents, inputs, outputs)
    weights[:, mates] = 0.0
    return Actor(agent.sizes, (weights, *agent.weights[1:]))


def summary(won: Any, drawn: Any, in_time: Any, stats: Any) -> dict[str, float]:
    """Averages over matches, for one hero of the team. A draw does not count as a win."""
    total = dict(zip(STATS, stats.sum(axis=0).tolist(), strict=True))
    low, high = wilson(int(won.sum()), len(won))
    minutes = total["ticks"] / TICKS_PER_SECOND / 60.0
    return {
        "win": float(won.mean()),
        "win_low": low,
        "win_high": high,
        "win_by_destroying_the_base": float((won & in_time).mean()),
        "base_destroyed": float(in_time.mean()),
        "draw": float(drawn.mean()),
        "loss": float(1.0 - won.mean() - drawn.mean()),
        "win_as_blue": float(won[::2].mean()),
        "win_as_red": float(won[1::2].mean()),
        "different_matches": float(len(np.unique(stats, axis=0))),
        "minutes": minutes / len(won),
        "kills": total["kills"] / len(won),
        "deaths": total["deaths"] / len(won),
        "level_at_the_end": total["level"] / len(won),
        "items_at_the_end": total["items"] / len(won),
        "gold_per_minute": total["gold"] / minutes,
        "fractures_per_minute": total["fractures"] / minutes,
        "share_of_fractures_shared": total["shared_fractures"] / max(total["fractures"], 1.0),
        "kills_after_the_tower_fell": total["kills_after_the_tower_fell"] / len(won),
        "share_of_kills_together": total["kills_together"] / max(total["kills"], 1.0),
        "assists": total["assists"] / len(won),
        "wardens": total["wardens"] / len(won),
        "hero_damage_per_minute": total["hero_damage"] / minutes,
        "minion_damage_per_minute": total["minion_damage"] / minutes,
        "building_damage_per_minute": total["building_damage"] / minutes,
        "creature_damage_per_minute": total["creature_damage"] / minutes,
        "tower_damage_taken_per_minute": total["tower_damage_taken"] / minutes,
        "lances_per_minute": total["lances"] / minutes,
        "lance_hero_hit_rate": total["lances_that_hit_the_hero"] / max(total["lances"], 1.0),
        "slipsteps_per_minute": total["slipsteps"] / minutes,
        "other_abilities_per_minute": total["other_abilities"] / minutes,
        "ultimates_per_minute": total["ultimates"] / minutes,
        "self_heals_per_minute": total["self_heals"] / minutes,
        "share_of_self_heals_when_low": total["self_heals_when_low"]
        / max(total["self_heals"], 1.0),
        "area_heals_per_minute": total["area_heals"] / minutes,
        "recalls_per_minute": total["recalls"] / minutes,
        "share_of_recalls_that_worked": total["came_home"] / max(total["recalls"], 1.0),
        "healing_per_minute": total["healing"] / minutes,
        "idle_share": total["idle_ticks"] / total["ticks"],
        "fountain_share": total["fountain_ticks"] / total["ticks"],
        "share_of_time_together": total["together_ticks"] / total["ticks"],
    }


def wilson(wins: int, matches: int) -> tuple[float, float]:
    """The 95% confidence interval of a win rate (Wilson score interval)."""
    z, rate = 1.959964, wins / matches
    middle = rate + z * z / (2 * matches)
    spread = z * math.sqrt(rate * (1 - rate) / matches + z * z / (4 * matches * matches))
    scale = 1 + z * z / matches
    return max((middle - spread) / scale, 0.0), min((middle + spread) / scale, 1.0)


def table(report: dict[str, dict[str, float]]) -> str:
    """The report as text, one column per opponent."""
    names = list(next(iter(report.values())))
    lines = [f"{'':<28}" + "".join(f"{opponent:>10}" for opponent in report)]
    for name in names:
        lines.append(f"{name:<28}" + "".join(f"{row[name]:>10.3f}" for row in report.values()))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate an agent.")
    parser.add_argument("name", help="run, run@update or the name of a scripted bot")
    parser.add_argument("--matches", type=int, default=200, help="against each opponent")
    parser.add_argument("--heroes", type=int, default=1, help="in each team")
    parser.add_argument("--map", choices=MAPS, default="lane")
    parser.add_argument("--mixed", action="store_true", help="heroes drawn by chance")
    parser.add_argument(
        "--blind", action="store_true", help="also against itself, blind for its teammates"
    )
    given = parser.parse_args()
    torch.set_num_threads(THREADS)
    numba.set_num_threads(min(THREADS, numba.get_num_threads()))
    who = contestant(given.name)
    game = MAPS[given.map](given.heroes)
    rivals: dict[str, Contestant] = {bot.name.lower(): bot for bot in BOTS}
    if given.blind and isinstance(who, Actor):
        rivals["blind"] = blinded(who, game)
    report = {
        name: evaluate(who, rival, given.matches, game=game, mixed=given.mixed)
        for name, rival in rivals.items()
    }
    print(table(report))
    if isinstance(who, Actor):
        checkpoint = find_checkpoint(given.name)
        written = checkpoint.with_name(checkpoint.stem.replace("checkpoint", "evaluation"))
        kept = {"seed": SEED, "matches": given.matches, "mixed": given.mixed} | report
        written.with_suffix(".json").write_text(json.dumps(kept, indent=2) + "\n")


if __name__ == "__main__":
    main()
