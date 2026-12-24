"""Show a match to every client that connects.

uv run python -m backend --blue first --red pusher       # watch
uv run python -m backend --blue human --red first        # play against it
uv run python -m backend --blue human,first --red first  # two against two, with an agent
uv run python -m backend --replay replays/some-match.npz
"""

import argparse
import logging
from dataclasses import replace
from pathlib import Path

import torch
import uvicorn

from backend.app import create_app
from backend.arena import contest, rerun
from simulation import MatchConfig
from simulation.config import three_lanes


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m backend", description="Show live matches.")
    who = "human, a scripted bot (idle, random, pusher, hunter), a run, or run@update. "
    who += "One name for the whole team, or one for each hero: a,b"
    parser.add_argument("--blue", default="pusher", help=who)
    parser.add_argument("--red", default="hunter", help=who)
    parser.add_argument("--heroes", type=int, default=1, help="in each team")
    parser.add_argument("--map", choices=("lane", "three-lanes"), default="lane")
    parser.add_argument("--seed", type=int, default=0, help="of the first match")
    parser.add_argument("--speed", type=float, default=1.0, help="2 plays twice as fast")
    parser.add_argument("--save", action="store_true", help="keep every match in replays/")
    parser.add_argument("--replay", type=Path, help="show this recording instead")
    parser.add_argument("--port", type=int, default=8765)
    given = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    torch.set_num_threads(1)  # one small decision at a time
    if given.replay:
        arena = rerun(given.replay, given.speed)
    else:
        save_to = Path("replays") if given.save else None
        game = three_lanes(given.heroes) if given.map == "three-lanes" else MatchConfig()
        game = replace(game, heroes_per_team=given.heroes)
        arena = contest(given.blue, given.red, given.seed, given.speed, game, save_to)
    uvicorn.run(
        create_app(arena),
        host="127.0.0.1",  # only this computer
        port=given.port,
        log_level="warning",
        ws_max_size=4096,  # orders are short
    )


if __name__ == "__main__":
    main()
