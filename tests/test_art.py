"""The pictures of the world must show the maps that the rules use."""

import json
from pathlib import Path

import pytest

from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import welcome
from simulation.config import MAPS

ART = Path(__file__).parents[1] / "art"


@pytest.mark.parametrize(
    ("painted", "map_", "heroes"), [("duel", "lane", 1), ("threes", "three-lanes", 3)]
)
def test_the_world_is_painted_for_the_map_of_the_rules(
    painted: str, map_: str, heroes: int
) -> None:
    players = [controller("random")] * (2 * heroes)
    live = LiveMatch(("a", "b"), players, 1, MAPS[map_](heroes))
    shown = json.loads((ART / f"{painted}.json").read_text())
    assert shown == json.loads(json.dumps(welcome(live)["map"]))
