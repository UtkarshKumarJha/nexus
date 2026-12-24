"""Guarantees that hold for whole processes, so each one is checked in a fresh interpreter."""

import os
import subprocess
import sys

PLAY = """
import sys
import numpy as np
from simulation import COMMAND, MatchConfig, Outcome, new_match, state_hash, step
match = new_match(MatchConfig(), seed=7)
rng = np.random.default_rng(7)
while match.outcome == Outcome.ONGOING and match.tick < int(sys.argv[1]):
    commands = np.zeros(2, COMMAND)
    commands["move_x"] = rng.uniform(-1.0, 1.5, 2) * (1, -1)  # a pull towards the middle
    commands["move_y"] = rng.uniform(-1.5, 1.5, 2)
    commands["action"], commands["target"] = rng.integers(0, 4, 2), rng.integers(0, 30, 2)
    commands["aim_x"], commands["aim_y"] = rng.uniform(-1.0, 1.0, (2, 2))
    step(match, commands)
    if match.tick == 1200:
        print(state_hash(match))
print(match.outcome.name, state_hash(match))
"""

IMPORTS = """
import sys, simulation, agents.arena
# _distutils_hack is loaded by Python itself at every start when setuptools is installed.
allowed = set(sys.stdlib_module_names) | {"_distutils_hack", "agents", "simulation"}
allowed |= {"numpy", "numba", "llvmlite"}
loaded = {name.partition(".")[0] for name, module in sys.modules.items()
          if getattr(module, "__file__", None)}
print(sorted(loaded - allowed))
"""


def start(code: str, *args: str, **env: str) -> subprocess.Popen[str]:
    command = [sys.executable, "-c", code, *args]
    return subprocess.Popen(command, env=os.environ | env, stdout=subprocess.PIPE, text=True)


def printed(process: subprocess.Popen[str]) -> list[str]:
    output, _ = process.communicate(timeout=120)
    assert process.returncode == 0
    return output.splitlines()


def test_a_replay_is_identical_across_processes_and_without_the_compiler() -> None:
    first = start(PLAY, "100000", PYTHONHASHSEED="1")
    second = start(PLAY, "100000", PYTHONHASHSEED="2")
    uncompiled = start(PLAY, "1200", NUMBA_DISABLE_JIT="1")  # a minute of play: it is slow
    after_a_minute, end = printed(first)
    assert not end.startswith("ONGOING")
    assert printed(second) == [after_a_minute, end]
    assert printed(uncompiled)[0] == after_a_minute


def test_simulation_and_bots_load_nothing_but_numpy_and_numba() -> None:
    assert printed(start(IMPORTS)) == ["[]"]
