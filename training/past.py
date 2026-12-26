"""Which earlier versions of itself a learner meets again.

A version that still beats the learner comes back often, one that it always beats hardly ever. This
is the prioritised self-play of AlphaStar's league (Vinyals and others, 2019). With versions drawn
at random, learners went in circles: they forgot answers they had already found.
"""

from collections import Counter

import numpy as np

RIVALS = 8  # versions that play at the same time
SELDOM = 0.01  # the weight of a version that always loses, next to 1 for one that always wins


class Past:
    """Versions are numbered from 0, the untrained one. Everything here is saved with a run."""

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.points: dict[int, float] = {}  # the learner's share when it last met each version

    def remember(self, results: Counter[tuple[int, str]]) -> None:
        """Take the results against each version. They replace older ones: the learner changes."""
        for version in {version for version, _ in results}:
            won, drawn, lost = (results[version, result] for result in ("win", "draw", "loss"))
            self.points[version] = (won + drawn / 2) / (won + drawn + lost)

    def draw(self, newest: int, rivals: int = RIVALS) -> list[int]:
        """The newest version, and others by how dangerous they are. A new one is met soon."""
        weights = np.array([(1 - self.points.get(v, 0.0)) ** 2 + SELDOM for v in range(newest)])
        random = np.random.default_rng((self.seed, newest))
        size = min(rivals - 1, newest)
        if size == 0:
            return [newest]
        others = random.choice(newest, size, replace=False, p=weights / weights.sum())
        return [newest, *others.tolist()]
