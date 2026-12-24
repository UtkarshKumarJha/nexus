"""Guarantees that hold for whole processes, so each one is checked in a fresh interpreter."""

import os
import subprocess
import sys

PLAY = """
import numpy as np
from simulation import COMMAND, MatchConfig, new_match, state_hash, step
match = new_match(MatchConfig(), seed=7)
rng = np.random.default_rng(7)
for _ in range(3000):
    commands = np.zeros(2, COMMAND)
    commands["move_x"] = rng.uniform(-1.0, 1.5, 2) * (1, -1)  # a pull towards the middle
    commands["move_y"] = rng.uniform(-1.5, 1.5, 2)
    commands["action"], commands["target"] = rng.integers(0, 4, 2), (1, 0)
    commands["aim_x"], commands["aim_y"] = rng.uniform(-1.0, 1.0, (2, 2))
    step(match, commands)
print(state_hash(match))
"""

IMPORTS = """
import sys, simulation
allowed = set(sys.stdlib_module_names) | {"simulation", "numpy", "numba", "llvmlite"}
loaded = {name.partition(".")[0] for name, module in sys.modules.items()
          if getattr(module, "__file__", None)}
print(sorted(loaded - allowed))
"""


def run(code: str, **env: str) -> str:
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ | env,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


def test_a_replay_is_identical_across_processes_and_without_the_compiler() -> None:
    compiled = run(PLAY, PYTHONHASHSEED="1")
    assert compiled == run(PLAY, PYTHONHASHSEED="2")
    assert compiled == run(PLAY, NUMBA_DISABLE_JIT="1")


def test_simulation_loads_nothing_but_numpy_and_numba() -> None:
    assert run(IMPORTS) == "[]"
