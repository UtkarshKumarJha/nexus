"""Let agents play each other, and show who beats whom.

    uv run python -m training.ladder first@100 first@400 first pusher

A run name means its newest checkpoint, `run@update` an earlier one. Self-play can improve against
itself and still go in circles, so later versions must beat earlier ones, and not only the last.
"""

import argparse

import numba
import numpy as np
import numpy.typing as npt
import torch

from simulation import MatchConfig
from simulation.config import MAPS
from training.evaluate import Contestant, contestant, evaluate
from training.run import THREADS


def ladder(
    contestants: list[Contestant], matches: int, game: MatchConfig | None = None
) -> npt.NDArray[np.float64]:
    """Share of points each row takes from each column. A draw is half a point for both."""
    points = np.full((len(contestants), len(contestants)), 0.5)
    for i, one in enumerate(contestants):
        for j in range(i):
            result = evaluate(one, contestants[j], matches, game=game)
            points[i, j] = result["win"] + result["draw"] / 2
            points[j, i] = 1.0 - points[i, j]
    return points


def main() -> None:
    parser = argparse.ArgumentParser(description="Let agents play each other.")
    parser.add_argument("names", nargs="+", help="run, run@update or the name of a scripted bot")
    parser.add_argument("--matches", type=int, default=100, help="for each pair")
    parser.add_argument("--heroes", type=int, default=1, help="in each team")
    parser.add_argument("--map", choices=MAPS, default="lane")
    given = parser.parse_args()
    torch.set_num_threads(THREADS)
    numba.set_num_threads(min(THREADS, numba.get_num_threads()))
    game = MAPS[given.map](given.heroes)
    points = ladder([contestant(name) for name in given.names], given.matches, game)
    width = max(map(len, given.names)) + 2
    print(" " * width + "".join(f"{name:>{width}}" for name in given.names) + "   average")
    for name, row in zip(given.names, points, strict=True):
        others = (row.sum() - 0.5) / max(len(row) - 1, 1)
        print(f"{name:<{width}}" + "".join(f"{p:>{width}.2f}" for p in row) + f"{others:>10.2f}")


if __name__ == "__main__":
    main()
