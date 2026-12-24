"""Which state layout runs a MOBA tick fast enough on a CPU? Evidence for docs/DECISIONS.md D-003.

Runs one representative tick (nearest-enemy search, chase or attack, body separation, damage)
through four implementations of the same rules and checks that they agree before timing them.
This is not the NEXUS simulation: it exists only to compare layouts.

    uv run python -m benchmarks.state_layout
"""

import os
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from numba import njit

DT = 0.05
HALF_LENGTH, HALF_WIDTH = 20.0, 6.0
ATTACK_PERIOD = 20
UNIT = np.dtype(
    [(name, "f8") for name in ("x", "y", "hp", "speed", "radius", "range")]
    + [(name, "i8") for name in ("ready", "team")]
)
MAX_HP, DAMAGE = 100.0, 9.0
Array = np.ndarray[Any, Any]


def make_units(n: int, seed: int = 0) -> Array:
    rng = np.random.default_rng(seed)
    units = np.zeros(n, UNIT)
    units["x"] = rng.uniform(-HALF_LENGTH, HALF_LENGTH, n)
    units["y"] = rng.uniform(-HALF_WIDTH, HALF_WIDTH, n)
    units["hp"], units["speed"], units["radius"] = MAX_HP, 3.5, 0.5
    units["range"] = np.where(np.arange(n) % 3 == 0, 5.0, 1.5)
    units["team"] = np.arange(n) % 2
    return units


@dataclass(slots=True)
class Unit:
    x: float
    y: float
    hp: float
    speed: float
    radius: float
    range: float
    ready: int
    team: int


def tick_objects(units: list[Unit], tick: int) -> None:
    n = len(units)
    dx, dy, damage = [0.0] * n, [0.0] * n, [0.0] * n
    for i, u in enumerate(units):
        best, best_d2 = -1, float("inf")
        for j, v in enumerate(units):
            if i == j:
                continue
            ox, oy = v.x - u.x, v.y - u.y
            d2 = ox * ox + oy * oy
            if v.team != u.team and d2 < best_d2:
                best, best_d2 = j, d2
            reach = u.radius + v.radius
            if 0.0 < d2 < reach * reach:
                d = d2**0.5
                push = 0.5 * (reach - d) / d
                dx[i] -= ox * push
                dy[i] -= oy * push
        target = units[best]
        dist = best_d2**0.5
        if dist > u.range:
            dx[i] += (target.x - u.x) / dist * u.speed * DT
            dy[i] += (target.y - u.y) / dist * u.speed * DT
        elif tick >= u.ready:
            damage[best] += DAMAGE
            u.ready = tick + ATTACK_PERIOD
    for i, u in enumerate(units):
        u.x = min(max(u.x + dx[i], -HALF_LENGTH), HALF_LENGTH)
        u.y = min(max(u.y + dy[i], -HALF_WIDTH), HALF_WIDTH)
        u.hp -= damage[i]
        if u.hp <= 0.0:
            u.hp = MAX_HP  # keep the population, and so the workload, constant


def tick_numpy(units: Array, tick: int) -> None:
    x, y, team = units["x"], units["y"], units["team"]
    ox, oy = x[None, :] - x[:, None], y[None, :] - y[:, None]
    d2 = ox * ox + oy * oy
    reach = units["radius"][:, None] + units["radius"][None, :]
    touching = (d2 > 0.0) & (d2 < reach * reach)
    d = np.sqrt(np.where(touching, d2, 1.0))
    push = np.where(touching, 0.5 * (reach - d) / d, 0.0)
    dx, dy = -(ox * push).sum(axis=1), -(oy * push).sum(axis=1)

    rows = np.arange(len(units))
    target = np.where(team[:, None] != team[None, :], d2, np.inf).argmin(axis=1)
    dist = np.sqrt(d2[rows, target])
    chase = dist > units["range"]
    step = np.where(chase, units["speed"] * DT / np.maximum(dist, 1e-9), 0.0)
    dx += ox[rows, target] * step
    dy += oy[rows, target] * step
    attack = ~chase & (tick >= units["ready"])
    damage = np.bincount(target[attack], minlength=len(units)) * DAMAGE
    units["ready"][attack] = tick + ATTACK_PERIOD

    units["x"] = np.clip(x + dx, -HALF_LENGTH, HALF_LENGTH)
    units["y"] = np.clip(y + dy, -HALF_WIDTH, HALF_WIDTH)
    hp = units["hp"] - damage
    units["hp"] = np.where(hp <= 0.0, MAX_HP, hp)


@njit(cache=True)
def tick_columns(
    x: Array, y: Array, hp: Array, speed: Array, radius: Array, reach_: Array,
    ready: Array, team: Array, tick: int,
) -> None:  # fmt: skip
    n = len(x)
    dx, dy, damage = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(n):
        best, best_d2 = -1, np.inf
        for j in range(n):
            if i == j:
                continue
            ox, oy = x[j] - x[i], y[j] - y[i]
            d2 = ox * ox + oy * oy
            if team[j] != team[i] and d2 < best_d2:
                best, best_d2 = j, d2
            reach = radius[i] + radius[j]
            if 0.0 < d2 < reach * reach:
                d = np.sqrt(d2)
                push = 0.5 * (reach - d) / d
                dx[i] -= ox * push
                dy[i] -= oy * push
        dist = np.sqrt(best_d2)
        if dist > reach_[i]:
            dx[i] += (x[best] - x[i]) / dist * speed[i] * DT
            dy[i] += (y[best] - y[i]) / dist * speed[i] * DT
        elif tick >= ready[i]:
            damage[best] += DAMAGE
            ready[i] = tick + ATTACK_PERIOD
    for i in range(n):
        x[i] = min(max(x[i] + dx[i], -HALF_LENGTH), HALF_LENGTH)
        y[i] = min(max(y[i] + dy[i], -HALF_WIDTH), HALF_WIDTH)
        hp[i] -= damage[i]
        if hp[i] <= 0.0:
            hp[i] = MAX_HP


@njit(cache=True)
def tick_records(units: Array, tick: int) -> None:
    """The same compiled rules on one structured array, passed as a single argument."""
    tick_columns(
        units["x"], units["y"], units["hp"], units["speed"], units["radius"], units["range"],
        units["ready"], units["team"], tick,
    )  # fmt: skip


def ticks_per_second(step: Callable[[int], None], budget_s: float = 0.4) -> float:
    """Median over five windows, after a warm-up that also absorbs JIT compilation."""
    tick = 0
    for _ in range(20):
        step(tick)
        tick += 1
    rates = []
    for _ in range(5):
        count, start = 0, time.perf_counter()
        while (elapsed := time.perf_counter() - start) < budget_s:
            for _ in range(10):
                step(tick)
                tick += 1
            count += 10
        rates.append(count / elapsed)
    return statistics.median(rates)


def main() -> None:
    os.sched_setaffinity(0, {0})  # one core, so a hybrid CPU cannot migrate us mid-run
    print(f"{'units':>5} {'layout':<28}{'ticks/s':>12}{'vs objects':>12}")
    for n in (32, 128):
        start = make_units(n)
        objects = [Unit(*row) for row in start.tolist()]
        vectors, records = start.copy(), start.copy()
        columns = [start[name].copy() for name in UNIT.names or ()]
        steps: dict[str, Callable[[int], None]] = {
            "Python objects": lambda t, o=objects: tick_objects(o, t),  # type: ignore[misc]
            "NumPy vectorised": lambda t, v=vectors: tick_numpy(v, t),  # type: ignore[misc]
            "Numba, separate columns": lambda t, c=columns: tick_columns(*c, t),  # type: ignore[misc]
            "Numba, structured array": lambda t, r=records: tick_records(r, t),  # type: ignore[misc]
        }
        for t in range(50):
            for step in steps.values():
                step(t)
        for name, column in zip(UNIT.names or (), columns, strict=True):
            for other in (vectors[name], records[name], [getattr(o, name) for o in objects]):
                np.testing.assert_allclose(column, other, atol=1e-6, err_msg=name)

        baseline = 0.0
        for name, step in steps.items():
            rate = ticks_per_second(step)
            baseline = baseline or rate
            print(f"{n:>5} {name:<28}{rate:>12,.0f}{rate / baseline:>11.1f}x")


if __name__ == "__main__":
    main()
