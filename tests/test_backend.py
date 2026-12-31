import asyncio
import json
from typing import Any

import pytest
import torch
from fastapi.testclient import TestClient

from agents.arena import play_match
from agents.scripted import pusher, random
from backend.app import create_app
from backend.arena import MAX_BEHIND, SPEEDS, contest
from backend.live import LiveMatch
from backend.players import controller, learned
from backend.protocol import ABILITIES, PROTOCOL, snapshot, welcome
from environment.actions import MOVES
from simulation import DECISION_TICKS, Action, EventKind, Kind, MatchConfig, Outcome, state_hash
from simulation.abilities import is_aimed
from simulation.contracts import Hero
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
        bias = policy.actor[-1].get_parameter("bias")
        bias[1] = bias[len(MOVES)] = 1e4  # always walk forward, and never recall by chance
    for slot, forward in ((0, 1.0), (1, -1.0)):
        players = [controller("idle"), controller("idle")]
        players[slot] = learned(policy.player())
        shown = LiveMatch(("a", "b"), players, seed=0)
        shown.match.entities["y"][slot] = 5.0  # its own base is not in the way there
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


def test_an_event_tells_which_action_did_the_damage() -> None:
    shown, named = live(), dict[str, set[str]]()
    while shown.match.outcome is Outcome.ONGOING:
        shown.tick()
        message = snapshot(shown)
        kinds = {unit["id"]: unit.get("hero", unit["kind"]) for unit in message["units"]}
        for event in message["events"]:
            assert ("action" in event) == (event["kind"] == "damage")
            if event["kind"] == "damage":
                named.setdefault(kinds.get(event["source"], "gone"), set()).add(event["action"])
    assert named["minion"] == {"attack"}
    assert {"attack", "Lance"} <= named["kestrel"]


def test_players_see_an_aim_for_what_the_rules_aim() -> None:
    live = LiveMatch(("a", "b"), (controller("idle"), controller("idle")), seed=0)
    for hero in Hero:
        aims = welcome(live)["aims"][hero.name.lower()]
        assert len(aims) == len(ABILITIES[hero]) - 1  # a recall has none
        for i, aim in enumerate(aims):
            goes_somewhere = aim is not None and aim["reach"] > 0.0
            assert goes_somewhere == is_aimed(hero, Action.ABILITY_1 + i), (hero, i)


def test_clients_receive_the_match_from_the_moment_they_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("backend.arena.PICTURES", 1000)  # every tick, also at this speed
    arena = contest("pusher", "hunter", 5, speed=50.0, config=MatchConfig(time_limit=20.0))
    with TestClient(create_app(arena)) as web, web.websocket_connect("/match") as socket:
        first = socket.receive_json()
        assert (first["type"], first["protocol"]) == ("welcome", PROTOCOL)
        assert (first["names"], first["seed"]) == (["pusher", "hunter"], 5)
        ticks: list[int] = []
        counted: list[list[dict[str, int]]] = []
        while (message := socket.receive_json())["type"] != "welcome":
            if message["type"] == "snapshot":
                ticks.append(message["tick"])
                last: dict[str, Any] = message
            elif message["type"] == "stats":
                counted.append(message["heroes"])
        assert ticks == list(range(401))
        assert last["outcome"] != "ongoing"
        assert len(counted) == 1 + 20  # at the start and every second, the last with the result
        assert counted[0][0] == {"hero_damage": 0, "building_damage": 0, "healing": 0}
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
        await asyncio.sleep(1.0)
        assert viewer not in arena.viewers  # it never read a message
        messages = [viewer.get_nowait() for _ in range(viewer.qsize())]
        assert (len(messages), messages[-1]) == (MAX_BEHIND + 1, None)
        paused = arena.live.match.tick
        await asyncio.sleep(0.05)
        assert arena.live.match.tick == paused
        playing.cancel()

    asyncio.run(scenario())


def sent(viewer: asyncio.Queue[str | None]) -> list[dict[str, Any]]:
    return [json.loads(viewer.get_nowait() or "null") for _ in range(viewer.qsize())]


def test_a_spectator_sets_the_speed_for_everyone_who_watches() -> None:
    async def scenario() -> None:
        arena = contest("idle", "idle", 0)
        one, two = arena.join(), arena.join()
        offer = {"type": "speed", "speed": 1.0, "choices": list(SPEEDS)}
        assert offer in sent(one) and offer in sent(two)
        arena.receive(one, {"type": "speed", "speed": 50})
        assert arena.speed == 50.0
        assert sent(one) == sent(two) == [offer | {"speed": 50.0}]
        for nonsense in (0, -1, 4, 1e9, "2", None, [2], float("nan")):
            arena.receive(one, {"type": "speed", "speed": nonsense})
            assert [message["type"] for message in sent(one)] == ["refused"]
        assert arena.speed == 50.0

    asyncio.run(scenario())


def test_nobody_changes_the_speed_while_people_play() -> None:
    async def scenario() -> None:
        arena = contest("human", "idle", 0)
        viewer = arena.join()
        assert {"type": "speed", "speed": 1.0, "choices": []} in sent(viewer)
        arena.receive(viewer, {"type": "speed", "speed": 2.0})
        assert [message["type"] for message in sent(viewer)] == ["refused"]
        assert arena.speed == 1.0

    asyncio.run(scenario())


def test_a_fast_match_sends_fewer_pictures_but_leaves_out_no_important_death() -> None:
    async def scenario() -> None:
        arena = contest("pusher", "hunter", 5, speed=100.0)
        viewer = arena.join()
        playing = asyncio.create_task(arena.run())
        important, shown = set[int](), list[dict[str, Any]]()
        tick = arena._tick

        def watched_tick() -> None:
            tick()
            match = arena.live.match
            for event in match.events:
                kind = match.entities["kind"][event["target"]]
                if event["kind"] == EventKind.DEATH and kind != Kind.MINION:
                    important.add(match.tick)

        arena._tick = watched_tick  # type: ignore[method-assign]
        while not shown or shown[-1]["outcome"] == "ongoing":
            await asyncio.sleep(0.01)
            shown += [message for message in sent(viewer) if message["type"] == "snapshot"]
        playing.cancel()
        ticks = {message["tick"] for message in shown}
        assert important and important <= ticks
        assert len(ticks) < shown[-1]["tick"] / 20

    asyncio.run(scenario())


def test_an_unknown_player_is_refused_at_the_start() -> None:
    with pytest.raises(FileNotFoundError, match="no checkpoints"):
        contest("nobody", "pusher", 0)


def test_spectators_see_what_heroes_are_doing_but_players_only_their_own_team() -> None:
    names = ("pusher", "hunter")
    shown = LiveMatch(names, tuple(map(controller, names)), 0, MatchConfig(waves_at_once=0))
    shown.tick()
    shown.commands["action"][:2], shown.commands["target"][0] = (Action.ATTACK, Action.NONE), 1
    everything, mine = snapshot(shown), snapshot(shown, team=0)
    blue_doing, red_doing = (unit["doing"] for unit in everything["units"][:2])
    assert (blue_doing["action"], blue_doing["target"]) == ("attack", 1)
    assert red_doing == {"action": "none", "target": -1, "walking": True}
    assert [unit["doing"] for unit in mine["units"][:2]] == [blue_doing, None]
    shown.commands["action"][0] = Action.ABILITY_2
    assert snapshot(shown)["units"][0]["doing"]["action"] == "Slipstep"


def test_a_stun_is_told_apart_from_a_root() -> None:
    names = ("random", "random")
    shown = LiveMatch(names, tuple(map(controller, names)), 0, MatchConfig(waves_at_once=0))
    shown.match.entities["stunned_until"][0] = shown.match.tick + 20
    shown.match.entities["rooted_until"][1] = shown.match.tick + 30
    waits = [(unit["stunned"], unit["held"]) for unit in snapshot(shown)["units"][:2]]
    assert waits == [(1.0, 0.0), (0.0, 1.5)]
