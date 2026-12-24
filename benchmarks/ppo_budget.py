"""How many samples per second can PPO consume on this CPU? Evidence for docs/DECISIONS.md D-006.

Times a policy of the planned size on random data, to learn how fast the simulation has to be
before it stops being the bottleneck. It measures compute cost only; nothing is learned.
PyTorch is not a project dependency yet, so run it in a throwaway environment:

    uv run --no-project --python 3.13 --with torch --with numpy \
        --index https://download.pytorch.org/whl/cpu python benchmarks/ppo_budget.py
"""

import time
from collections.abc import Callable

import torch
from torch import nn

OBS, HIDDEN, LOGITS = 128, 256, 21  # logits: 9 move directions + 4 actions + 8 target slots
SAMPLES, MINIBATCH, EPOCHS = 8192, 1024, 4


def rate(run: Callable[[], None], samples: int, budget_s: float = 1.5) -> float:
    run()
    count, start = 0, time.perf_counter()
    while (elapsed := time.perf_counter() - start) < budget_s:
        run()
        count += samples
    return count / elapsed


def main() -> None:
    net = nn.Sequential(
        nn.Linear(OBS, HIDDEN), nn.Tanh(), nn.Linear(HIDDEN, HIDDEN), nn.Tanh(),
        nn.Linear(HIDDEN, LOGITS + 1),
    )  # fmt: skip
    optimiser = torch.optim.Adam(net.parameters(), lr=3e-4)
    obs, target = torch.randn(SAMPLES, OBS), torch.randn(SAMPLES, LOGITS + 1)

    def update() -> None:
        for _ in range(EPOCHS):
            for rows in torch.randperm(SAMPLES).split(MINIBATCH):
                loss = (net(obs[rows]) - target[rows]).square().mean()
                optimiser.zero_grad()
                loss.backward()
                optimiser.step()

    for threads in (1, 4):
        torch.set_num_threads(threads)
        for batch in (2, 32, 256):
            with torch.no_grad():
                per_s = rate(lambda b=batch: net(obs[:b]), batch)  # type: ignore[misc]
            print(f"threads={threads} act    batch={batch:<4} {per_s:>12,.0f} decisions/s")
        print(
            f"threads={threads} update {EPOCHS} epochs   {rate(update, SAMPLES):>12,.0f} samples/s"
        )


if __name__ == "__main__":
    main()
