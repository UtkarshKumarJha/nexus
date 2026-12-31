"""Train an agent, and be able to stop, continue and explain it afterwards.

    uv run python -m training.run first --seed 1 --opponents idle random pusher
    uv run python -m training.run first --resume
    uv run python -m training.run second --start first --opponents pusher self past

Everything about a run is in `runs/<name>/`: its settings and code version, one line of numbers
per update, TensorBoard logs, and checkpoints. A resumed run continues exactly where the newest
checkpoint was made.
"""

import argparse
import json
import os
import subprocess
import time
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import numba
import torch
from torch.utils.tensorboard import SummaryWriter

from agents.actor import load_actor
from agents.checkpoints import RUNS, checkpoint_path, checkpoints, load_policy
from agents.policy import Policy
from simulation.config import MAPS
from training.lane import Lane
from training.past import RIVALS, Past
from training.ppo import PPOConfig, Rollout, collect, update
from training.vector import HELD_OUT, Matches, Player, Rewards

THREADS = 1  # more hardly help and mostly wait for each other: docs/DECISIONS.md D-018


@dataclass(frozen=True, slots=True)
class RunConfig:
    seed: int
    opponents: tuple[str, ...] = ("idle", "random", "pusher")  # each gets an equal share
    heroes: int = 1  # in each team
    map: str = "lane"
    mixed: bool = False  # draw the heroes of every match by chance, instead of the usual ones
    buildings: float = 1.0  # how much of their hp they have; less makes a short game for beginners
    rewards: str = "hints"  # or points, contest, stakes, careful: training/vector.py
    matches: int = 64
    start: str | None = None  # begin with the agent of this run instead of an untrained one
    guests: tuple[str, ...] = ()  # the newest agents of these runs share the seats of "past"
    lessons: int = 0  # updates in which the pusher gives advice, fading from full weight to none
    home: float = 0.0  # reward for each second at home at the start of the run, fading to none
    home_updates: int = 200
    on_time: float = 1.0  # what a win or loss on time counts, against 1 for a destroyed base
    kill: float = 5.0  # points for killing a hero
    together: float = 0.0  # share of the rewards for teamwork that is paid: they cost matches
    explore: float = 0.0  # more weight for entropy at the start of the run, fading to none
    explore_updates: int = 200
    updates: int = 1000
    save_every: int = 50
    hidden: int = 256
    ppo: PPOConfig = field(default_factory=PPOConfig)


def make_lane(config: RunConfig) -> Lane:
    """Matches of the learner against each opponent in turn, on both sides equally."""
    if HELD_OUT.name.lower() in config.opponents:
        raise ValueError(f"{HELD_OUT.name.lower()} is only for evaluation")
    if config.guests and ("past" not in config.opponents or len(config.guests) >= RIVALS):
        raise ValueError(f"guests need the opponent past, and there is room for {RIVALS - 1}")
    players = []
    for i in range(config.matches):
        name = config.opponents[i // 2 % len(config.opponents)]
        opponent = Player.LEARNER if name == "self" else Player[name.upper()]
        players.append((Player.LEARNER, opponent) if i % 2 == 0 else (opponent, Player.LEARNER))
    game = MAPS[config.map](config.heroes)
    tower, base = (
        replace(building, max_hp=building.max_hp * config.buildings)
        for building in (game.tower, game.base)
    )
    game = replace(game, tower=tower, base=base)
    rewards = Rewards[config.rewards.upper()]
    return Lane(Matches(players, config.seed, game, config.ppo.discount, rewards, config.mixed))


def train(folder: Path, config: RunConfig | None = None, stop_after: int | None = None) -> Policy:
    """Start a run with `config`, or continue the one in `folder` without it."""
    new = config is not None
    if config is None:
        config = read_config(folder)
    else:
        folder.mkdir(parents=True)  # refuses to overwrite an earlier run
        described = asdict(config) | {"code": code_version(), "torch": torch.__version__}
        (folder / "config.json").write_text(json.dumps(described, indent=2) + "\n")

    torch.manual_seed(config.seed)
    lane, past = make_lane(config), Past(config.seed)
    policy = lane.new_policy(config.hidden)
    optimiser = torch.optim.Adam(policy.parameters(), lr=config.ppo.learning_rate, eps=1e-5)
    if new and config.start:
        teacher = load_policy(checkpoints(folder.parent / config.start)[-1])
        policy.load_state_dict(teacher.state_dict())
    if new:
        save(folder, 0, policy, optimiser, lane, past)
    done = restore(checkpoints(folder)[-1], policy, optimiser, lane, past)
    guests = {
        -number: load_actor(checkpoints(folder.parent / run)[-1])
        for number, run in enumerate(config.guests, 1)
    }

    log = folder / "metrics.jsonl"
    earlier = log.read_text().splitlines(keepends=True) if log.exists() else []
    log.write_text("".join(earlier[:done]))  # drop updates newer than the checkpoint
    last = min(config.updates, stop_after or config.updates)
    with log.open("a") as lines, SummaryWriter(folder, purge_step=done + 1) as board:
        for number in range(done + 1, last + 1):
            if (number - 1) % config.save_every == 0:
                past.remember(lane.against)
                lane.against.clear()
                lane.meet({})
            if "past" in config.opponents and not lane.rivals:  # new ones, or after a resume
                versions = past.draw((number - 1) // config.save_every, RIVALS - len(guests))
                paths = {v: checkpoint_path(folder, v * config.save_every) for v in versions}
                lane.meet({v: load_actor(path) for v, path in paths.items()} | guests)
            for group in optimiser.param_groups:
                group["lr"] = config.ppo.learning_rate * (1 - (number - 1) / config.updates)
            lesson = fading(number, config.lessons)
            lane.matches.home = config.home * fading(number, config.home_updates)
            lane.matches.on_time, lane.matches.kill = config.on_time, config.kill
            lane.matches.together = config.together
            entropy = config.ppo.entropy + config.explore * fading(number, config.explore_updates)
            ppo = replace(config.ppo, entropy=entropy)
            row = {"update": number} | improve(policy, optimiser, lane, ppo, lesson)
            row["decisions"] = number * config.ppo.steps * int(lane.seats.sum())
            if number % 10 == 0:  # matches last longer than one update
                row |= win_rates(lane)
                lane.results.clear()
                print({name: round(value, 3) for name, value in row.items()}, flush=True)
            lines.write(json.dumps(row) + "\n")
            lines.flush()
            for name, value in row.items():
                board.add_scalar(name, value, number)
            if number % config.save_every == 0 or number == last:
                save(folder, number, policy, optimiser, lane, past)
    return policy


def fading(number: int, updates: int) -> float:
    """The weight of a help for beginners: 1 in the first update, and 0 after so many."""
    return max(0.0, 1 - (number - 1) / updates) if updates else 0.0


def improve(
    policy: Policy,
    optimiser: torch.optim.Optimizer,
    lane: Lane,
    config: PPOConfig,
    lesson: float = 0.0,
) -> dict[str, float]:
    """Play and learn once. Returns the numbers worth logging."""
    start = time.perf_counter()
    rollout = collect(policy, lane, config, lesson > 0.0)
    played = time.perf_counter()
    explored = explores(policy, rollout)
    row = update(policy, optimiser, rollout, config, lesson)
    learned = time.perf_counter()
    return (
        row
        | explored
        | {
            "return": rollout.returns.mean().item(),
            "decisions_per_second": len(rollout.decisions) / (learned - start),
            "share_of_time_playing": (played - start) / (learned - start),
        }
    )


@torch.no_grad()
def explores(policy: Policy, rollout: Rollout, most: int = 4096) -> dict[str, float]:
    """How often the agent tried something else than what it thinks best. The rest it exploits."""
    rows = torch.randperm(len(rollout.decisions))[:most]
    favourite, _ = policy.act(rollout.views.pick(rows), greedy=True)
    other = (favourite != rollout.decisions[rows]).float().mean(0)
    return {"explores_moves": other[0].item(), "explores_actions": other[1].item()}


def win_rates(lane: Lane) -> dict[str, float]:
    """Share of finished matches won and lost against each opponent. What is left was drawn."""
    rates = {}
    for opponent in {who for who, _ in lane.results}:
        results = {r: lane.results[opponent, r] for r in ("win", "loss", "draw")}
        for result in ("win", "loss"):
            share = results[result] / sum(results.values())
            name = "self" if opponent == Player.LEARNER else opponent.name.lower()
            rates[f"{result}_against_{name}"] = share
    return dict(sorted(rates.items()))


def save(
    folder: Path,
    number: int,
    policy: Policy,
    optimiser: torch.optim.Optimizer,
    lane: Lane,
    past: Past,
) -> None:
    """Write a checkpoint completely or not at all, even if the machine stops halfway."""
    state = {
        "update": number,
        "sizes": policy.sizes,
        "policy": policy.state_dict(),
        "optimiser": optimiser.state_dict(),
        "matches": lane.matches.state(),
        "results": dict(lane.results),
        "against": dict(lane.against),
        "points": dict(past.points),
        "random": torch.get_rng_state(),
    }
    path = checkpoint_path(folder, number)
    torch.save(state, path.with_suffix(".unfinished"))
    os.replace(path.with_suffix(".unfinished"), path)


def restore(
    checkpoint: Path,
    policy: Policy,
    optimiser: torch.optim.Optimizer,
    lane: Lane,
    past: Past,
) -> int:
    """Go back to exactly when a checkpoint was made. Returns the number of updates done."""
    state = torch.load(checkpoint, weights_only=False)  # our own file
    policy.load_state_dict(state["policy"])
    optimiser.load_state_dict(state["optimiser"])
    lane.matches.restore(state["matches"])
    lane.results, lane.against = Counter(state["results"]), Counter(state["against"])
    past.points = dict(state["points"])
    torch.set_rng_state(state["random"])
    return int(state["update"])


def read_config(folder: Path) -> RunConfig:
    """The settings a run was started with."""
    known = json.loads((folder / "config.json").read_text())
    known.pop("code"), known.pop("torch")
    known["ppo"], known["opponents"] = PPOConfig(**known["ppo"]), tuple(known["opponents"])
    known["guests"] = tuple(known.get("guests", ()))  # older runs had none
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
    parser.add_argument("--start", metavar="RUN", help="begin with the agent of an earlier run")
    parser.add_argument("--updates", type=int, default=RunConfig(0).updates)
    bots = [p.name.lower() for p in Player if p not in (Player.LEARNER, HELD_OUT)]
    choices = ["self", *bots]
    parser.add_argument("--opponents", nargs="+", choices=choices, default=RunConfig(0).opponents)
    parser.add_argument(
        "--guests", nargs="+", metavar="RUN", default=(), help="agents of other runs among the past"
    )
    parser.add_argument("--heroes", type=int, default=1, help="in each team")
    parser.add_argument("--map", choices=MAPS, default="lane")
    parser.add_argument("--mixed", action="store_true", help="heroes drawn by chance")
    parser.add_argument("--buildings", type=float, default=1.0, help="share of their hp")
    parser.add_argument("--rewards", choices=[r.name.lower() for r in Rewards], default="hints")
    parser.add_argument("--lessons", type=int, default=0, help="updates with a bot's advice")
    parser.add_argument("--home", type=float, default=0.0, help="reward per second at home")
    parser.add_argument("--home-updates", type=int, default=200, help="until it has faded")
    parser.add_argument("--on-time", type=float, default=1.0, help="worth of a win on time")
    parser.add_argument("--kill", type=float, default=5.0, help="points for killing a hero")
    parser.add_argument("--together", type=float, default=0.0, help="share of the team rewards")
    parser.add_argument("--explore", type=float, default=0.0, help="more entropy at the start")
    parser.add_argument("--explore-updates", type=int, default=200, help="until it has faded")
    parser.add_argument("--discount", type=float, default=PPOConfig().discount)
    parser.add_argument(
        "--threads", type=int, default=THREADS, help="more cost much and hardly help"
    )
    given = parser.parse_args()
    torch.set_num_threads(given.threads)
    numba.set_num_threads(min(given.threads, numba.get_num_threads()))
    config = RunConfig(
        given.seed,
        tuple(given.opponents),
        given.heroes,
        given.map,
        given.mixed,
        buildings=given.buildings,
        rewards=given.rewards,
        start=given.start,
        guests=tuple(given.guests),
        lessons=given.lessons,
        home=given.home,
        home_updates=given.home_updates,
        on_time=given.on_time,
        kill=given.kill,
        together=given.together,
        explore=given.explore,
        explore_updates=given.explore_updates,
        updates=given.updates,
        ppo=PPOConfig(discount=given.discount),
    )
    train(RUNS / given.name, None if given.resume else config)


if __name__ == "__main__":
    main()
