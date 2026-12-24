import asyncio
import json
from typing import Any

import pytest
import torch
from fastapi.testclient import TestClient

from agents.arena import play_match
from agents.scripted import pusher, random
from backend.app import create_app
from backend.arena import MAX_BEHIND, contest
from backend.live import LiveMatch
from backend.players import controller, learned
from backend.protocol import PROTOCOL, snapshot, welcome
from simulation import DECISION_TICKS, MatchConfig, Outcome, state_hash
from training.lane import Lane
from training.vector import Matches, Player


def live(blue: str = "pusher", red: str = "random", seed: int = 3) -> LiveMatch:
    return LiveMatch((blue, red), (controller(blue), controller(red)), seed)


def test_a_live_match_is_the_same_match_as_a_headless_one() -> None:
    shown = live()
    while shown.match.outcome is Outcome.ONGOING:
        shown.tick()
    assert state_hash(shown.match) == state_hash(play_match(pusher, random, seed=3))


def test_a_trained_agent_controls_a_hero() -> None:
    torch.manual_seed(0)
    policy = Lane(Matches([(Player.LEARNER, Player.IDLE)], seed=0)).new_policy(hidden=16)
    with torch.no_grad():
        policy.actor[-1].get_parameter("bias")[1] = 1e4  # always walk forward
    for slot, forward in ((0, 1.0), (1, -1.0)):
        players = [controller("idle"), controller("idle")]
        players[slot] = learned(policy)
        shown = LiveMatch(("a", "b"), players, seed=0)
        start = shown.match.entities["x"][slot]
        for _ in range(10 * DECISION_TICKS):
            shown.tick()
        assert (shown.match.entities["x"][slot] - start) * forward > 5.0


def test_a_snapshot_shows_each_living_unit_under_a_number_of_its_own() -> None:
    shown, seen = live(), dict[int, tuple[str, int]]()
    for _ in range(1300):  # more than two waves
        shown.tick()
        message = json.loads(json.dumps(snapshot(shown)))
        ids = [unit["id"] for unit in message["units"]]
        assert len(ids) == len(set(ids))
        alive = int((shown.match.entities["hp"] > 0.0).sum())
        dead_heroes = int((shown.match.entities["hp"][:2] <= 0.0).sum())
        assert len(ids) == alive + dead_heroes
        for unit in message["units"]:
            who = (unit["kind"], unit["team"])
            assert seen.setdefault(unit["id"], who) == who
        assert all(event["target"] in seen for event in message["events"] if event["target"] >= 0)
    assert sum(kind == "minion" for kind, _ in seen.values()) == 24
    assert message["tick"] == 1300


def test_clients_receive_the_match_from_the_moment_they_connect() -> None:
    arena = contest("pusher", "hunter", 5, speed=50.0, config=MatchConfig(time_limit=20.0))
    with TestClient(create_app(arena)) as web, web.websocket_connect("/match") as socket:
        first = socket.receive_json()
        assert (first["type"], first["protocol"]) == ("welcome", PROTOCOL)
        assert (first["names"], first["seed"]) == (["pusher", "hunter"], 5)
        ticks: list[int] = []
        while (message := socket.receive_json())["type"] != "welcome":
            if message["type"] == "snapshot":
                ticks.append(message["tick"])
                last: dict[str, Any] = message
        assert ticks == list(range(401))
        assert last["outcome"] != "ongoing"
        assert (message["type"], message["seed"]) == ("welcome", 6)  # the next match
        with web.websocket_connect("/match") as late:
            assert late.receive_json() == welcome(arena.live)
            assert late.receive_json()["tick"] >= 0


def test_nobody_watching_pauses_and_a_slow_viewer_is_dropped() -> None:
    async def scenario() -> None:
        arena = contest("idle", "idle", 0, speed=100.0)
        playing = asyncio.create_task(arena.run())
        await asyncio.sleep(0.05)
        assert arena.live.match.tick == 0
        viewer = arena.join()
        await asyncio.sleep(0.5)
        assert viewer not in arena.viewers  # it never read a message
        messages = [viewer.get_nowait() for _ in range(viewer.qsize())]
        assert (len(messages), messages[-1]) == (MAX_BEHIND + 1, None)
        paused = arena.live.match.tick
        await asyncio.sleep(0.05)
        assert arena.live.match.tick == paused
        playing.cancel()

    asyncio.run(scenario())


def test_an_unknown_player_is_refused_at_the_start() -> None:
    with pytest.raises(FileNotFoundError, match="no checkpoints"):
        contest("nobody", "pusher", 0)
