"""Show a match to every client that connects.

uv run python -m backend --blue first --red pusher
"""

import argparse
import logging

import torch
import uvicorn

from backend.app import create_app
from backend.arena import Arena


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m backend", description="Show live matches.")
    who = "a scripted bot (idle, random, pusher, hunter), a run, or run@update"
    parser.add_argument("--blue", default="pusher", help=who)
    parser.add_argument("--red", default="hunter", help=who)
    parser.add_argument("--seed", type=int, default=0, help="of the first match")
    parser.add_argument("--speed", type=float, default=1.0, help="2 plays twice as fast")
    parser.add_argument("--port", type=int, default=8765)
    given = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    torch.set_num_threads(1)  # one small decision at a time
    arena = Arena(given.blue, given.red, given.seed, given.speed)
    uvicorn.run(create_app(arena), host="127.0.0.1", port=given.port, log_level="warning")


if __name__ == "__main__":
    main()
