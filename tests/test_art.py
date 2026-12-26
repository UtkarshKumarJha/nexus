"""The pictures of the world must show the map that the rules use."""

import json
from pathlib import Path

from backend.live import LiveMatch
from backend.players import controller
from backend.protocol import welcome

ART = Path(__file__).parents[1] / "art"


def test_the_world_is_painted_for_the_map_of_the_rules() -> None:
    live = LiveMatch(("a", "b"), (controller("random"), controller("random")), 1)
    painted = json.loads((ART / "duel.json").read_text())
    assert painted == json.loads(json.dumps(welcome(live)["map"]))
