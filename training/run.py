"""Train an agent, and be able to stop, continue and explain it afterwards.

    uv run python -m training.run first --seed 1 --opponents idle random pusher
    uv run python -m training.run first --resume

Everything about a run is in `runs/<name>/`: its settings and code version, one line of numbers
per update, TensorBoard logs, and checkpoints. A resumed run continues exactly where the newest
checkpoint was made.
"""

import argparse
import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numba
import torch
from torch.utils.tensorboard import SummaryWriter

from agents.policy import Policy
from training.lane import Lane
from training.ppo import PPOConfig, collect, update
from training.vector import HELD_OUT, Matches, Player

RUNS = Path("runs")
THREADS = 4  # more are no faster on the development laptop (benchmarks/vector.py)


@dataclass(frozen=True, slots=True)
class RunConfig:
    seed: int
    opponents: tuple[str, ...] = ("idle", "random", "pusher")  # each gets an equal share
    matches: int = 64
    updates: int = 1000
    save_every: int = 50
    hidden: int = 256
    ppo: PPOConfig = field(default_factory=PPOConfig)


def make_lane(config: RunConfig) -> Lane:
    """Matches of the learner against each opponent in turn, on both sides equally."""
    if HELD_OUT.name.lower() in config.opponents:
        raise ValueError(f"{HELD_OUT.name.lower()} is only for evaluation")
    players = []
    for i in range(config.matches):
        opponent = Player[config.opponents[i // 2 % len(config.opponents)].upper()]
        players.append((Player.LEARNER, opponent) if i % 2 == 0 else (opponent, Player.LEARNER))
    return Lane(Matches(players, config.seed, discount=config.ppo.discount))


def train(folder: Path, config: RunConfig | None = None, stop_after: int | None = None) -> Policy:
    """Start a run with `config`, or continue the one in `folder` without it."""
    if config is None:
        config = read_config(folder)
        checkpoint = torch.load(checkpoints(folder)[-1], weights_only=False)  # our own file
    else:
        folder.mkdir(parents=True)  # refuses to overwrite an earlier run
        described = asdict(config) | {"code": code_version(), "torch": torch.__version__}
        (folder / "config.json").write_text(json.dumps(described, indent=2) + "\n")
        checkpoint = None

    torch.manual_seed(config.seed)
    lane = make_lane(config)
    policy = lane.new_policy(config.hidden)
    optimiser = torch.optim.Adam(policy.parameters(), lr=config.ppo.learning_rate, eps=1e-5)
    first = 1
    if checkpoint is not None:
        policy.load_state_dict(checkpoint["policy"])
        optimiser.load_state_dict(checkpoint["optimiser"])
        lane.matches.restore(checkpoint["matches"])
        lane.results.update(checkpoint["results"])
        torch.set_rng_state(checkpoint["random"])
        first = checkpoint["update"] + 1

    log = folder / "metrics.jsonl"
    earlier = log.read_text().splitlines(keepends=True) if log.exists() else []
    log.write_text("".join(earlier[: first - 1]))  # drop updates newer than the checkpoint
    last = min(config.updates, stop_after or config.updates)
    with log.open("a") as lines, SummaryWriter(folder, purge_step=first) as board:
        for number in range(first, last + 1):
            start = time.perf_counter()
            rollout = collect(policy, lane, config.ppo)
            played = time.perf_counter()
            row = update(policy, optimiser, rollout, config.ppo)
            done = time.perf_counter()
            decisions = len(rollout.decisions)
            row |= {
                "return": rollout.returns.mean().item(),
                "decisions": number * decisions,
                "decisions_per_second": decisions / (done - start),
                "share_of_time_playing": (played - start) / (done - start),
            }
            if number % 10 == 0:  # matches last longer than one update
                row |= win_rates(lane)
                lane.results.clear()
            lines.write(json.dumps({"update": number} | row) + "\n")
            lines.flush()
            for name, value in row.items():
                board.add_scalar(name, value, number)
            if number % 10 == 0:
                print(number, {name: round(value, 3) for name, value in row.items()}, flush=True)
            if number % config.save_every == 0 or number == last:
                state = {
                    "update": number,
                    "sizes": policy.sizes,
                    "policy": policy.state_dict(),
                    "optimiser": optimiser.state_dict(),
                    "matches": lane.matches.state(),
                    "results": dict(lane.results),
                    "random": torch.get_rng_state(),
                }
                save(state, folder / f"checkpoint_{number:06}.pt")
    return policy


def win_rates(lane: Lane) -> dict[str, float]:
    """Share of finished matches won and lost against each opponent. What is left was drawn."""
    rates = {}
    for opponent in {who for who, _ in lane.results}:
        results = {r: lane.results[opponent, r] for r in ("win", "loss", "draw")}
        for result in ("win", "loss"):
            share = results[result] / sum(results.values())
            rates[f"{result}_against_{opponent.name.lower()}"] = share
    return dict(sorted(rates.items()))


def save(state: dict[str, Any], path: Path) -> None:
    """Write a checkpoint completely or not at all, even if the machine stops halfway."""
    unfinished = path.with_suffix(".unfinished")
    torch.save(state, unfinished)
    os.replace(unfinished, path)


def checkpoints(folder: Path) -> list[Path]:
    """All checkpoints of a run, oldest first."""
    return sorted(folder.glob("checkpoint_*.pt"))


def load_policy(checkpoint: Path) -> Policy:
    """The policy in a checkpoint."""
    state = torch.load(checkpoint, weights_only=False)  # our own file
    policy = Policy(**state["sizes"])
    policy.load_state_dict(state["policy"])
    return policy


def read_config(folder: Path) -> RunConfig:
    """The settings a run was started with."""
    known = json.loads((folder / "config.json").read_text())
    known.pop("code"), known.pop("torch")
    known["ppo"], known["opponents"] = PPOConfig(**known["ppo"]), tuple(known["opponents"])
    return RunConfig(**known)


def code_version() -> str:
    """The commit, with a mark if files were changed since."""
    command = ["git", "describe", "--always", "--dirty", "--long", "--tags"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Train an agent.")
    parser.add_argument("name", help="the folder in runs/")
    parser.add_argument("--resume", action="store_true", help="continue from the last checkpoint")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--updates", type=int, default=RunConfig(0).updates)
    choices = [p.name.lower() for p in Player if p not in (Player.LEARNER, HELD_OUT)]
    parser.add_argument("--opponents", nargs="+", choices=choices, default=RunConfig(0).opponents)
    given = parser.parse_args()
    torch.set_num_threads(THREADS)
    numba.set_num_threads(min(THREADS, numba.get_num_threads()))
    config = RunConfig(given.seed, tuple(given.opponents), updates=given.updates)
    train(RUNS / given.name, None if given.resume else config)


if __name__ == "__main__":
    main()
