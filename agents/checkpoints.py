"""Where trained agents are kept, and how to find one by name."""

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agents.policy import Policy

RUNS = Path("runs")


def checkpoint_path(folder: Path, number: int) -> Path:
    return folder / f"checkpoint_{number:06}.pt"


def checkpoints(folder: Path) -> list[Path]:
    """All checkpoints of a run, oldest first."""
    return sorted(folder.glob("checkpoint_*.pt"))


def find_checkpoint(name: str) -> Path:
    """The newest checkpoint of `run`, or the one of `run@update`."""
    run, _, number = name.partition("@")
    if number:
        return checkpoint_path(RUNS / run, int(number))
    found = checkpoints(RUNS / run)
    if not found:
        raise FileNotFoundError(f"{RUNS / run} holds no checkpoints")
    return found[-1]


def load_policy(checkpoint: Path) -> "Policy":
    """The network in a checkpoint, to go on training it. To play, `load_actor` is enough."""
    import torch  # only here: whoever just plays should not have to load it

    from agents.policy import Policy

    state = torch.load(checkpoint, weights_only=False)  # our own file
    with torch.random.fork_rng(devices=[]):  # a run must not notice that a rival was loaded
        policy = Policy(**state["sizes"])
    policy.load_state_dict(state["policy"])
    return policy
