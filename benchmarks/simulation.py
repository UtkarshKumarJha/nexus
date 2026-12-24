"""How fast is the real game? Replays recorded matches through `step`, so bots are not timed.

uv run python -m benchmarks.simulation
"""

import os
import resource
import statistics
import time

import numpy as np

from agents.arena import HOLD
from agents.scripted import pusher
from simulation import COMMAND, MatchConfig, Outcome, new_match, step

MATCHES, REPEATS = 4, 7


def record(seed: int) -> list[np.ndarray]:
    """The commands of one match between two pushers, one entry per tick."""
    state = new_match(MatchConfig(), seed)
    commands, rng, log = np.zeros(2, COMMAND), np.random.default_rng(seed), []
    while state.outcome == Outcome.ONGOING:
        if state.tick % HOLD == 0:
            for slot in range(2):
                pusher(state.entities, state.rules, state.tick, slot, rng, commands[slot])
        log.append(commands.copy())
        step(state, commands)
    return log


def main() -> None:
    os.sched_setaffinity(0, {0})  # one core
    start = time.perf_counter()
    step(new_match(MatchConfig(), 0), np.zeros(2, COMMAND))
    compile_s = time.perf_counter() - start
    matches = [record(seed) for seed in range(MATCHES)]
    ticks = sum(len(match) for match in matches)

    rates = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        for seed, match in enumerate(matches):
            state = new_match(MatchConfig(), seed)
            for commands in match:
                step(state, commands)
        rates.append(ticks / (time.perf_counter() - start))
    median = statistics.median(rates)
    print(f"load average      {os.getloadavg()[0]:.1f}")
    print(f"compilation       {compile_s:.1f} s, once per process")
    print(f"ticks per second  {median:,.0f} (from {min(rates):,.0f} to {max(rates):,.0f})")
    print(f"one tick          {1e6 / median:.1f} us")
    print(f"matches per second {median * MATCHES / ticks:.1f}, {ticks / MATCHES:,.0f} ticks each")
    print(f"peak memory       {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024:.0f} MB")


if __name__ == "__main__":
    main()
