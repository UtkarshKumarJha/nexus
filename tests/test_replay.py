from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from agents.scripted import pusher, random
from simulation import COMMAND, DECISION_TICKS, MatchConfig, Outcome, new_match, state_hash, step
from simulation.replay import Player, Recorder, Replay, ReplayError, load, save

CONFIG = MatchConfig(time_limit=60.0, wave_interval=20.0)


@pytest.fixture(scope="module")
def recording() -> tuple[Replay, str]:
    match, commands = new_match(CONFIG, seed=9), np.zeros(2, COMMAND)
    recorder = Recorder(("pusher", "random"), 9, CONFIG)
    while match.outcome is Outcome.ONGOING:
        if match.tick % DECISION_TICKS == 0:
            for slot, bot in enumerate((pusher, random)):
                bot(match.entities, match.rules, match.tick, slot, 9, commands[slot])
        step(match, commands)
        recorder.add(match, commands)
    return recorder.replay(), state_hash(match)


def test_a_saved_match_plays_again_exactly(recording: tuple[Replay, str], tmp_path: Path) -> None:
    replay, final = recording
    path = tmp_path / "match.npz"
    save(replay, path)
    player = Player(load(path))
    while player.match.outcome is Outcome.ONGOING:
        player.tick()
    assert state_hash(player.match) == final
    assert player.replay.names == ("pusher", "random")
    assert path.stat().st_size < 200_000
    with pytest.raises(FileExistsError):
        save(replay, path)


def test_a_changed_match_is_noticed(recording: tuple[Replay, str]) -> None:
    replay, _ = recording
    commands = replay.commands.copy()
    commands["move_x"][50, 0] *= -1.0
    faster = replace(CONFIG, hero=replace(CONFIG.hero, move_speed=3.6))
    for changed in (replace(replay, commands=commands), replace(replay, config=faster)):
        player = Player(changed)
        with pytest.raises(ReplayError, match="differs"):
            while player.match.outcome is Outcome.ONGOING:
                player.tick()
    player = Player(replace(replay, commands=replay.commands[:30]))
    with pytest.raises(ReplayError, match="ends before"):
        for _ in range(31):
            player.tick()


def test_other_files_are_refused(tmp_path: Path) -> None:
    text, arrays = tmp_path / "text.npz", tmp_path / "arrays.npz"
    text.write_text("not a recording")
    np.savez(arrays, commands=np.zeros((1, 2), COMMAND))
    for path in (text, arrays, tmp_path / "missing.npz"):
        with pytest.raises(ReplayError):
            load(path)
