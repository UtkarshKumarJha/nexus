"""The real client, without a window. Skipped where Godot is not installed (see README.md)."""

import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest
import uvicorn

from backend.app import create_app
from backend.arena import Arena, contest, lineup
from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import ABILITIES, ITEMS, PROTOCOL, Message, snapshot, welcome
from simulation import MatchConfig, Outcome
from simulation.config import three_lanes
from simulation.contracts import Item

ROOT = Path(__file__).parent.parent
CLIENT = ROOT / "godot_client"
LOCAL = ROOT / ".godot-bin" / "godot"
GODOT = os.environ.get("NEXUS_GODOT") or (str(LOCAL) if LOCAL.exists() else shutil.which("godot"))
needs_godot = pytest.mark.skipif(GODOT is None, reason="Godot is not installed")


def run_godot(*arguments: str) -> str:
    """Godot's output. It exits with 0 even after script errors, so the text is what counts."""
    command = [str(GODOT), "--headless", "--path", str(CLIENT), *arguments]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120)
    output = done.stdout + done.stderr
    assert done.returncode == 0, output
    assert "ERROR" not in output, output
    assert "WARNING" not in output, output
    return output


def test_client_and_server_speak_the_same_protocol() -> None:
    script = (CLIENT / "connection.gd").read_text()
    versions = re.findall(r"^const PROTOCOL := (\d+)$", script, re.MULTILINE)
    assert versions == [str(PROTOCOL)]


def test_every_ability_and_item_has_its_own_picture() -> None:
    listed = (
        (CLIENT / "kit.gd").read_text().split("const SIGNS: Array[String] = [")[1].split("\n]")[0]
    )
    signs = re.findall(r'"(\w+)"', listed)
    named = {name for names in ABILITIES.values() for name in names}
    assert sorted(signs) == sorted(named | {item.name.lower() for item in Item})
    assert [*ITEMS] == [*Item]  # the client finds what was bought by its number
    # They are in the sheet in the order in which they were painted.
    assert signs == re.findall(r'^    "(\w+)": \(', (ROOT / "art" / "icons.py").read_text(), re.M)


@needs_godot
def test_the_client_shows_a_whole_match_without_errors(tmp_path: Path) -> None:
    run_godot("--import")
    shown = LiveMatch(("a", "b"), (controller("pusher"), controller("random")), seed=0)
    messages = [welcome(shown)]
    while shown.match.outcome is Outcome.ONGOING:
        shown.tick()
        messages.append(snapshot(shown))
    happened = {event["kind"] for message in messages[1:] for event in message["events"]}
    assert {"damage", "death", "cast", "level_up"} <= happened
    replay(messages, tmp_path)


def replay(messages: list[Message], folder: Path, *wishes: str) -> None:
    recording = folder / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, messages)))
    output = run_godot(
        *("--fixed-fps", "60"),  # as fast as possible
        *("-s", "res://tests/replay.gd", "--", f"--messages={recording}", *wishes),
    )
    units = len(messages[-1]["units"])
    assert f"shown {len(messages)} messages, {units} units at the end" in output


@needs_godot
def test_a_blow_is_felt(tmp_path: Path) -> None:
    shown = LiveMatch(("a", "b"), (controller("idle"), controller("idle")), seed=0)
    messages = [welcome(shown)]
    for _ in range(5):
        shown.tick()
        messages.append(snapshot(shown, team=None))
    recording = tmp_path / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, messages)))
    assert "blows are felt" in run_godot("-s", "res://tests/feel.gd", "--", str(recording))


@needs_godot
def test_what_happens_can_be_heard(tmp_path: Path) -> None:
    config = replace(MatchConfig(), roster=("kestrel",), red_roster=("bastion",))
    shown = LiveMatch(("a", "b"), (controller("archer"), controller("archer")), 0, config)
    messages = [welcome(shown)]
    while shown.match.outcome is Outcome.ONGOING:
        shown.tick()
        messages.append(snapshot(shown, None))
    recording = tmp_path / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, messages)))
    script = ("-s", "res://tests/sounds.gd", "--", str(recording))
    output = run_godot("--fixed-fps", "20", *script)
    assert "without a file: []" in output
    heard = dict(re.findall(r"(\w+):(\d+)", output.split("heard ")[1].splitlines()[0]))
    assert {"bow", "arrow_hit", "lance", "lance_hit", "steel", "tower", "hero_down"} <= heard.keys()
    assert heard["nexus_down"] == heard["victory"] == "1"


@needs_godot
def test_a_player_in_a_team_sees_the_panels_and_the_fog(tmp_path: Path) -> None:
    names = lineup("hunter", "hunter", 3)
    shown = LiveMatch(names, [controller(name) for name in names], seed=5, config=three_lanes(3))
    messages = [welcome(shown)]
    for _ in range(900):
        shown.tick()
        messages.append(snapshot(shown, team=0))
    assert any(message["hidden"] for message in messages[1:])
    dead = [u for m in messages[1:] for u in m["units"] if u["kind"] == "hero" and u["hp"] <= 0]
    assert dead
    replay(messages, tmp_path, "--mine=0")


@needs_godot
def test_the_picture_gets_simpler_when_drawing_is_too_slow() -> None:
    assert "quality works" in run_godot("-s", "res://tests/quality.gd")


@needs_godot
def test_each_building_breaks_down_alone() -> None:
    assert "ruins work" in run_godot("-s", "res://tests/ruins.gd")


@needs_godot
def test_a_building_smokes_and_burns_when_it_is_hurt() -> None:
    assert "wounds work" in run_godot("-s", "res://tests/wounds.gd")


@needs_godot
def test_all_sparks_and_stones_share_one_node() -> None:
    assert "swarms work" in run_godot("-s", "res://tests/swarm.gd")


@needs_godot
def test_a_body_leans_into_its_start_and_its_turns() -> None:
    assert "balance works" in run_godot("-s", "res://tests/balance.gd")


@needs_godot
def test_a_cape_swings_like_a_weight() -> None:
    assert "cloth works" in run_godot("-s", "res://tests/cloth.gd")


@needs_godot
def test_all_soldiers_of_a_kind_are_drawn_in_one_go() -> None:
    assert "ranks work" in run_godot("-s", "res://tests/ranks.gd")


@needs_godot
def test_a_blow_pushes_a_body_and_the_last_one_throws_it() -> None:
    assert "blows work" in run_godot("-s", "res://tests/blow.gd")


@needs_godot
def test_only_who_reaches_far_shoots() -> None:
    assert "strikes work" in run_godot("-s", "res://tests/strike.gd")


@needs_godot
def test_heads_turn_to_whom_they_watch() -> None:
    assert "eyes work" in run_godot("-s", "res://tests/gaze.gd")


@needs_godot
def test_bars_of_heroes_make_room_for_each_other() -> None:
    assert "bars work" in run_godot("-s", "res://tests/bars.gd")


@needs_godot
def test_kills_and_streaks_are_called_out() -> None:
    assert "calls work" in run_godot("-s", "res://tests/herald.gd")


@needs_godot
def test_the_camera_goes_to_the_largest_fight() -> None:
    assert "director works" in run_godot("-s", "res://tests/director.gd")


@needs_godot
def test_a_nexus_bursts_in_the_picture_before_the_result_covers_it(tmp_path: Path) -> None:
    config = MatchConfig()
    tower, base = replace(config.tower, max_hp=50.0), replace(config.base, max_hp=50.0)
    config = replace(config, tower=tower, base=base)
    shown = LiveMatch(("a", "b"), (controller("pusher"), controller("idle")), 0, config)
    messages = [welcome(shown)]
    while shown.match.outcome is Outcome.ONGOING:
        shown.tick()
        messages.append(snapshot(shown, None))
    recording = tmp_path / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, [messages[0], *messages[-40:]])))
    script = ("-s", "res://tests/ending.gd", "--", str(recording))
    assert "the end works" in run_godot("--fixed-fps", "60", *script)


@needs_godot
def test_units_walk_evenly_when_snapshots_come_late(tmp_path: Path) -> None:
    shown = LiveMatch(("a", "b"), (controller("idle"), controller("idle")), seed=0)
    recording = tmp_path / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, [welcome(shown), snapshot(shown)])))
    output = run_godot("-s", "res://tests/steady.gd", "--", str(recording))
    off = re.search(r"no step is more than (\d+)% too long or short", output)
    assert off, output
    assert int(off[1]) <= 15


@contextmanager
def running(arena: Arena) -> Iterator[str]:
    """The address of a server that shows this arena."""
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(arena), port=port, log_level="error"))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        while not server.started:
            time.sleep(0.01)
        yield f"ws://127.0.0.1:{port}/match"
    finally:
        server.should_exit = True
        thread.join()


@needs_godot
def test_the_client_connects_to_a_running_server() -> None:
    arena = contest("pusher", "hunter", 0)
    with running(arena) as address:
        run_godot("--quit-after", "240", "--", f"--server={address}")
    assert arena.live.match.tick > 20  # it only plays while somebody watches


@needs_godot
def test_a_spectator_sets_the_speed_with_the_buttons() -> None:
    arena = contest("pusher", "hunter", 0)
    with running(arena) as address:
        output = run_godot("-s", "res://tests/speed.gd", "--", f"--server={address}")
    assert "buttons \N{MINUS SIGN} 0.5x 1x 2x 3x 5x 10x 50x 100x +" in output
    assert "10x: 10, faster: 50, slower: 10, slowest: 0.5, and slower: 0.5" in output
    assert arena.speed == 0.5


@needs_godot
def test_a_person_can_play_with_mouse_and_keyboard() -> None:
    with running(contest("human", "idle", 0, config=MatchConfig(waves_at_once=0))) as address:
        output = run_godot("-s", "res://tests/play.gd", "--", f"--server={address}")
    walked = re.search(r"walked to within ([\d.]+)", output)
    assert walked is not None, output
    assert float(walked[1]) < 0.3
    assert "a lance is kept" in output
    assert "threw a lance" in output
    assert 'bought ["boots"]' in output and "the shop is closed" in output  # it is far from home
