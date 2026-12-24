"""The real client, without a window. Skipped where Godot is not installed (see README.md)."""

import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from backend.app import create_app
from backend.arena import Arena
from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import PROTOCOL, snapshot, welcome
from simulation import Outcome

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
    recording = tmp_path / "messages.jsonl"
    recording.write_text("\n".join(map(json.dumps, messages)))
    output = run_godot(
        *("--fixed-fps", "60"),  # as fast as possible
        *("-s", "res://tests/replay.gd", "--", f"--messages={recording}"),
    )
    units = len(messages[-1]["units"])
    assert f"shown {len(messages)} messages, {units} units at the end" in output


@needs_godot
def test_the_client_connects_to_a_running_server() -> None:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    arena = Arena("pusher", "hunter", seed=0)
    settings = uvicorn.Config(create_app(arena), port=port, log_level="error")
    server = uvicorn.Server(settings)
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        while not server.started:
            time.sleep(0.01)
        run_godot("--quit-after", "240", "--", f"--server=ws://127.0.0.1:{port}/match")
        assert arena.live.match.tick > 20  # it only plays while somebody watches
    finally:
        server.should_exit = True
        thread.join()
