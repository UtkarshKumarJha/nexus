"""How many decisions per second can training get out of the environment?

Plays many matches at once and includes observations, masks, rewards and restarts. The learner's
decisions are fixed, so no neural network is measured.

    uv run python -m benchmarks.vector
"""

import os
import statistics
import time

import numba
import numpy as np

from training.vector import Matches, Player

MATCHES, STEPS, REPEATS = 64, 60, 5


def main() -> None:
    walk = np.zeros((MATCHES, 2, 3), np.int64)
    walk[:, :, 0] = 1  # everyone walks forward, so heroes and minions meet
    print(f"load average {os.getloadavg()[0]:.1f}, {MATCHES} matches at once")
    for opponent in (Player.LEARNER, Player.PUSHER):
        for threads in (1, 2, 4, 8):
            numba.set_num_threads(threads)
            matches = Matches([(Player.LEARNER, opponent)] * MATCHES, seed=0)
            matches.step(walk)  # compile
            rates = []
            for _ in range(REPEATS):
                start = time.perf_counter()
                for _ in range(STEPS):
                    matches.step(walk)
                rates.append(MATCHES * STEPS / (time.perf_counter() - start))
            rate = statistics.median(rates)
            print(
                f"against {opponent.name:<8} {threads} threads  {rate:>9,.0f} decisions/s "
                f"= {4 * rate:>9,.0f} ticks/s"
            )


if __name__ == "__main__":
    main()
