"""Recorded matches: the seed, the settings and every command. The game itself does the rest.

A recording also holds the fingerprint of the state every few seconds. If another machine or
version plays it differently, that is noticed instead of showing a match that never happened.
"""

import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

import numpy as np

from simulation.config import TICKS_PER_SECOND, MatchConfig, UnitStats
from simulation.contracts import COMMAND, Outcome, Records
from simulation.match import MatchState, new_match, state_hash, step

FORMAT = 1
CHECK_EVERY = 5 * TICKS_PER_SECOND


class ReplayError(ValueError):
    """The file is not a recording, or this version of the game plays it differently."""


@dataclass(frozen=True, slots=True)
class Replay:
    names: tuple[str, ...]
    seed: int
    config: MatchConfig
    commands: Records  # (ticks, heroes)
    hashes: tuple[str, ...]  # after every CHECK_EVERY ticks, and at the end


class Recorder:
    """Call `add` after every tick of a match."""

    def __init__(self, names: tuple[str, ...], seed: int, config: MatchConfig) -> None:
        self.names, self.seed, self.config = names, seed, config
        self._commands: list[Records] = []
        self._hashes: list[str] = []

    def add(self, match: MatchState, commands: Records) -> None:
        self._commands.append(commands.copy())
        if match.tick % CHECK_EVERY == 0 or match.outcome != Outcome.ONGOING:
            self._hashes.append(state_hash(match))

    def replay(self) -> Replay:
        commands = np.array(self._commands, COMMAND)
        return Replay(self.names, self.seed, self.config, commands, tuple(self._hashes))


class Player:
    """Plays a recording one tick at a time, and checks that it is still the same match."""

    def __init__(self, replay: Replay) -> None:
        self.replay, self.names, self.seed = replay, replay.names, replay.seed
        self.match = new_match(replay.config, replay.seed)
        self.commands = np.zeros(len(replay.names), COMMAND)  # of the newest tick
        self._checked = 0

    def tick(self) -> None:
        if self.match.tick >= len(self.replay.commands):
            raise ReplayError("the recording ends before the match does")
        self.commands = self.replay.commands[self.match.tick]
        step(self.match, self.commands)
        if self.match.tick % CHECK_EVERY == 0 or self.match.outcome != Outcome.ONGOING:
            expected = self.replay.hashes[self._checked : self._checked + 1]
            if expected != (state_hash(self.match),):
                raise ReplayError(f"the match differs from the recording at tick {self.match.tick}")
            self._checked += 1


def save(replay: Replay, path: Path) -> None:
    about = {
        "format": FORMAT,
        "names": replay.names,
        "seed": replay.seed,
        "config": asdict(replay.config),
        "hashes": replay.hashes,
    }
    with path.open("xb") as file:  # never replace an earlier recording
        np.savez_compressed(file, about=np.array(json.dumps(about)), commands=replay.commands)


def load(path: Path) -> Replay:
    try:
        with np.load(path, allow_pickle=False) as file:  # a recording may come from a stranger
            about, commands = json.loads(str(file["about"])), file["commands"]
        if about["format"] != FORMAT or commands.dtype != COMMAND:
            raise ReplayError(f"{path} was recorded by another version of the game")
        config = _config(about["config"])
        return Replay(
            tuple(about["names"]), int(about["seed"]), config, commands, tuple(about["hashes"])
        )
    except ReplayError:
        raise
    except (KeyError, TypeError, ValueError, OSError, BadZipFile) as problem:
        raise ReplayError(f"{path} is not a recording: {problem}") from problem


def _config(numbers: dict[str, Any]) -> MatchConfig:
    units = {f.name for f in fields(MatchConfig) if f.type is UnitStats}
    values: dict[str, Any] = {
        name: UnitStats(**value) if name in units else value for name, value in numbers.items()
    }
    for name in ("roster", "red_roster"):
        values[name] = tuple(values[name])
    return MatchConfig(**values)
