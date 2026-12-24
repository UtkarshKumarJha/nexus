"""Play an agent against fixed opponents and report what really happened.

    uv run python -m training.evaluate first          # the newest checkpoint in runs/first
    uv run python -m training.evaluate pusher         # a scripted bot, as a yardstick

Every match is played once from start to end, half of them on each side, with seeds that no
training run uses. The agent samples from its policy: nothing in the game is random after the
start, so always taking the best choice would replay nearly the same match.
"""

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numba
import numpy as np
import torch

from agents.policy import Policy
from simulation import Outcome
from simulation.config import TICKS_PER_SECOND
from training.lane import Lane
from training.run import RUNS, THREADS, checkpoints, load_policy
from training.telemetry import STATS
from training.vector import Matches, Player

SEED = 10**9  # training seeds are far below
OPPONENTS = (Player.IDLE, Player.RANDOM, Player.PUSHER, Player.HUNTER)


@torch.no_grad()
def evaluate(
    who: Policy | Player,
    opponents: tuple[Player, ...] = OPPONENTS,
    matches: int = 200,
    seed: int = SEED,
) -> dict[str, dict[str, float]]:
    """Results and habits of `who` against each opponent, over `matches` matches each."""
    me = Player.LEARNER if isinstance(who, Policy) else who
    pairs = [(me, o) if i % 2 == 0 else (o, me) for o in opponents for i in range(matches)]
    seats = np.arange(len(pairs)) % 2
    lane = Lane(Matches(pairs, seed))
    torch.manual_seed(seed)
    decisions = torch.zeros((int(lane.seats.sum()), 3), dtype=torch.long)
    outcomes = np.full(len(pairs), Outcome.ONGOING)
    stats = np.zeros((len(pairs), len(STATS)))
    while (outcomes == Outcome.ONGOING).any():
        if isinstance(who, Policy):
            decisions, _ = who.act(lane.views())
        lane.step(decisions)
        ended = (outcomes == Outcome.ONGOING) & (lane.matches.outcomes != Outcome.ONGOING)
        outcomes[ended] = lane.matches.outcomes[ended]  # only the first match of each row counts
        stats[ended] = lane.matches.final_stats[ended, seats[ended]]
    won = outcomes == np.where(seats == 0, Outcome.BLUE_WIN, Outcome.RED_WIN)
    drawn = outcomes == Outcome.DRAW
    report = {}
    for i, opponent in enumerate(opponents):
        rows = slice(i * matches, (i + 1) * matches)
        report[opponent.name.lower()] = summary(won[rows], drawn[rows], stats[rows])
    return report


def summary(won: Any, drawn: Any, stats: Any) -> dict[str, float]:
    """Averages over matches. A draw does not count as a win."""
    total = dict(zip(STATS, stats.sum(axis=0).tolist(), strict=True))
    low, high = wilson(int(won.sum()), len(won))
    minutes = total["ticks"] / TICKS_PER_SECOND / 60.0
    return {
        "win": float(won.mean()),
        "win_low": low,
        "win_high": high,
        "draw": float(drawn.mean()),
        "loss": float(1.0 - won.mean() - drawn.mean()),
        "win_as_blue": float(won[::2].mean()),
        "win_as_red": float(won[1::2].mean()),
        "different_matches": float(len(np.unique(stats, axis=0))),
        "minutes": minutes / len(won),
        "kills": total["kills"] / len(won),
        "deaths": total["deaths"] / len(won),
        "kills_after_the_tower_fell": total["kills_after_the_tower_fell"] / len(won),
        "hero_damage_per_minute": total["hero_damage"] / minutes,
        "minion_damage_per_minute": total["minion_damage"] / minutes,
        "building_damage_per_minute": total["building_damage"] / minutes,
        "lances_per_minute": total["lances"] / minutes,
        "lance_hero_hit_rate": total["lances_that_hit_the_hero"] / max(total["lances"], 1.0),
        "slipsteps_per_minute": total["slipsteps"] / minutes,
        "idle_share": total["idle_ticks"] / total["ticks"],
        "fountain_share": total["fountain_ticks"] / total["ticks"],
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
    parser.add_argument("name", help="a folder in runs/, or the name of a scripted bot")
    parser.add_argument("--matches", type=int, default=200, help="against each opponent")
    given = parser.parse_args()
    torch.set_num_threads(THREADS)
    numba.set_num_threads(min(THREADS, numba.get_num_threads()))
    if given.name.upper() in Player.__members__:
        print(table(evaluate(Player[given.name.upper()], matches=given.matches)))
        return
    checkpoint: Path = checkpoints(RUNS / given.name)[-1]
    report = evaluate(load_policy(checkpoint), matches=given.matches)
    written = checkpoint.with_name(checkpoint.stem.replace("checkpoint", "evaluation") + ".json")
    written.write_text(json.dumps({"seed": SEED, "matches": given.matches, **report}, indent=2))
    print(f"{checkpoint}\n{table(report)}")


if __name__ == "__main__":
    main()
