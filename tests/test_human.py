import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from backend.arena import contest, lineup, rerun
from backend.human import Human, OrderError
from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import snapshot
from simulation import MatchConfig, Outcome, state_hash
from simulation.replay import Player, load
from tests.helpers import BLUE_HERO, RED_HERO, place


@pytest.fixture
def game() -> tuple[LiveMatch, Human]:
    """A person plays blue against someone who stands still, without minions."""
    human = Human()
    config = MatchConfig(waves_at_once=0)
    return LiveMatch(("human", "idle"), (human, controller("idle")), 0, config), human


def play(live: LiveMatch, ticks: int) -> None:
    for _ in range(ticks):
        live.tick()


def test_a_click_on_the_ground_walks_there_and_stops(game: tuple[LiveMatch, Human]) -> None:
    live, human = game
    place(live.match, BLUE_HERO, -5.0, 0.0)
    human.order(live.match, {"order": "walk", "x": -1.0, "y": 3.0})
    play(live, 10)
    assert live.match.entities["vx"][BLUE_HERO] > 0.0
    play(live, 40)
    hero = live.match.entities[BLUE_HERO]
    assert (hero["x"], hero["y"]) == pytest.approx((-1.0, 3.0), abs=0.2)
    assert (hero["vx"], hero["vy"]) == (0.0, 0.0)


def test_a_click_beyond_the_river_leads_over_the_lane(game: tuple[LiveMatch, Human]) -> None:
    live, human = game
    place(live.match, BLUE_HERO, -6.0, 6.0)
    human.order(live.match, {"order": "walk", "x": 6.0, "y": 6.0})
    play(live, 120)
    hero = live.match.entities[BLUE_HERO]
    assert (hero["x"], hero["y"]) == pytest.approx((6.0, 6.0), abs=0.2)


def test_a_click_on_an_enemy_walks_into_reach_and_keeps_attacking(
    game: tuple[LiveMatch, Human],
) -> None:
    live, human = game
    units = live.match.entities
    place(live.match, BLUE_HERO, -8.0, 0.0)
    place(live.match, RED_HERO, 4.0, 0.0)
    human.order(live.match, {"order": "attack", "target": RED_HERO})
    play(live, 100)
    assert units["x"][BLUE_HERO] == pytest.approx(-2.0, abs=0.3)  # reach 5 and two radii
    assert units["hp"][RED_HERO] <= 600.0 - 2 * 55.0
    human.order(live.match, {"order": "stop"})
    place(live.match, RED_HERO, 20.0, 0.0)
    before = units["x"][BLUE_HERO]
    play(live, 20)
    assert units["x"][BLUE_HERO] == before


def test_abilities_fly_towards_the_clicked_point_without_ending_the_walk(
    game: tuple[LiveMatch, Human],
) -> None:
    live, human = game
    place(live.match, BLUE_HERO, -5.0, 0.0)
    place(live.match, RED_HERO, -5.0, -6.0)
    human.order(live.match, {"order": "walk", "x": 3.0, "y": 0.0})
    human.order(live.match, {"order": "ability_1", "x": -5.0, "y": -4.0})
    play(live, 15)
    assert live.match.entities["hp"][RED_HERO] == 600.0 - 130.0
    assert live.match.entities["x"][BLUE_HERO] > -5.0
    human.order(live.match, {"order": "ability_2", "x": -30.0, "y": 0.0})
    play(live, 2)  # it starts on the tick after the cast
    assert live.match.entities["vx"][BLUE_HERO] < -10.0


def test_a_recall_ends_the_walk_and_the_next_click_ends_the_recall(
    game: tuple[LiveMatch, Human],
) -> None:
    live, human = game
    hero = live.match.entities[BLUE_HERO]
    place(live.match, BLUE_HERO, -5.0, 0.0)
    place(live.match, RED_HERO, -2.0, 5.0)  # near enough to be hit by whoever just stands around
    human.order(live.match, {"order": "walk", "x": 3.0, "y": 0.0})
    human.order(live.match, {"order": "recall", "x": 0.0, "y": 0.0})
    play(live, 50)
    assert (hero["x"], hero["recall_at"] > 0) == (-5.0, True)
    human.order(live.match, {"order": "walk", "x": 3.0, "y": 0.0})
    play(live, 5)
    assert (hero["x"] > -5.0, hero["recall_at"]) == (True, 0)
    human.order(live.match, {"order": "recall", "x": 0.0, "y": 0.0})
    play(live, 62)
    assert hero["x"] == -live.match.config.hero_spawn_x


def test_an_ultimate_goes_to_the_clicked_point_and_everybody_hears_of_it(
    game: tuple[LiveMatch, Human],
) -> None:
    live, human = game
    live.match.entities["level"][BLUE_HERO] = 3
    place(live.match, BLUE_HERO, -5.0, 0.0)
    human.order(live.match, {"order": "ultimate", "x": -1.0, "y": 2.0})
    play(live, 1)
    (shown,) = snapshot(live)["ultimates"]
    assert (shown["hero"], shown["x"], shown["y"], shown["left"]) == ("kestrel", -1.0, 2.0, 1.95)
    waits = [one["wait"] for one in snapshot(live)["units"][0]["abilities"]]
    assert waits == [0.0, 0.0, 39.95, 0.0, 0.0]
    play(live, 40)
    assert snapshot(live)["ultimates"] == []


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"order": "win"},
        {"order": ["walk"], "x": 1, "y": 2},
        {"order": "walk"},
        {"order": "walk", "x": "1", "y": 2},
        {"order": "walk", "x": float("nan"), "y": 2},
        {"order": "walk", "x": float("inf"), "y": 2},
        {"order": "ability_1", "x": True, "y": 2},
        {"order": "attack"},
        {"order": "attack", "target": 7},  # an empty minion slot or another match
        {"order": "attack", "target": -1},
        {"order": "attack", "target": 1e300},
        {"order": "attack", "target": float("nan")},
    ],
)
def test_malformed_orders_are_refused(game: tuple[LiveMatch, Human], bad: dict[str, Any]) -> None:
    live, human = game
    with pytest.raises(OrderError):
        human.order(live.match, bad)


def until(socket: Any, kind: str) -> dict[str, Any]:
    while (message := socket.receive_json())["type"] != kind:
        pass
    return dict(message)


def test_a_person_plays_over_the_network_and_the_match_waits_for_them(tmp_path: Path) -> None:
    arena = contest(
        "human", "human", 1, speed=20.0, config=MatchConfig(time_limit=10.0), save_to=tmp_path
    )
    with TestClient(create_app(arena)) as web:
        with web.websocket_connect("/match") as watcher, web.websocket_connect("/match") as person:
            assert until(watcher, "seats")["free"] == [0, 1]
            for nonsense in (
                *("no json", "[]", "{}", '{"type": ["join"]}', '{"type": "join", "seat": [0]}'),
                *('{"type": "join", "seat": false}', '{"type": "order", "order": "stop"}'),
            ):
                person.send_text(nonsense)
                assert until(person, "refused")["reason"]
            person.send_json({"type": "join", "seat": 2})
            assert "not free" in until(person, "refused")["reason"]
            person.send_json({"type": "join", "seat": 0})
            assert until(person, "seat")["seat"] == 0
            person.send_text(json.dumps({"type": "order", "order": "walk", "x": 0, "y": 5}))
            watcher.send_json({"type": "join", "seat": 0})
            assert until(watcher, "refused")
            person.send_text("[]")
            assert until(person, "refused")  # so the order has arrived too
            assert arena.live.match.tick == 0  # it waits for the second person
            watcher.send_json({"type": "join", "seat": 1})
            while (last := until(watcher, "snapshot"))["outcome"] == "ongoing":
                pass
            walked = next(unit for unit in last["units"] if unit["id"] == 0)
            assert walked["x"] > -10.0  # it started near -30, behind its base
            until(watcher, "welcome")
        assert not arena.ready.is_set()  # the person has left

    saved = next(tmp_path.glob("*-1.npz"))  # seed 1: the next match may have been saved too
    again = Player(load(saved))
    while again.match.outcome is Outcome.ONGOING:
        again.tick()
    assert again.match.entities["x"][0] == pytest.approx(walked["x"], abs=1e-3)

    show = rerun(saved, speed=50.0)
    with TestClient(create_app(show)) as web, web.websocket_connect("/match") as watcher:
        assert until(watcher, "welcome")["names"] == ["human", "human"]
        while (last := until(watcher, "snapshot"))["outcome"] == "ongoing":
            pass
        assert last["tick"] == again.match.tick
    assert len(state_hash(again.match)) == 32


def test_people_and_agents_can_share_a_team() -> None:
    assert lineup("human,pusher", "hunter") == ("human", "hunter", "pusher", "hunter")
    with pytest.raises(ValueError, match="3 players"):
        lineup("a,b", "c,d,e")
    arena = contest("human,pusher", "idle", 0)
    assert arena.live.match.config.heroes_per_team == 2
    assert list(arena.humans) == [0]
