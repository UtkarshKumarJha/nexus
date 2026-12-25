"""A trained agent that only plays: the actor of `agents/policy.py` in compiled loops.

It gives the same answers as the network in PyTorch, to six digits. PyTorch is built for large
batches: for one hero at a time it is five times slower, and loading it takes 190 MB. So a live
match does without it, and training uses it for the learner alone.
"""

import math
import pickle
import zipfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from numba import njit

type Floats = npt.NDArray[np.float32]
type Flags = npt.NDArray[np.bool_]
type Whole = npt.NDArray[np.int64]
# What each layer does, in turn: weights as (agents, inputs, outputs), and biases (agents, outputs).
type Weights = tuple[Floats, Floats, Floats, Floats, Floats, Floats]

STORAGES = {"FloatStorage": np.dtype("f4"), "ByteStorage": np.dtype("u1")}
KNOWN = ("collections", "numpy", "numpy._core.multiarray", "_codecs")


class Actor:
    """One agent, or several of the same shape that play at the same time: see `together`."""

    def __init__(self, sizes: dict[str, int], weights: Weights) -> None:
        self.sizes, self.weights = sizes, weights

    def act(
        self,
        views: Sequence[npt.NDArray[Any]],
        rows: Whole,
        luck: npt.NDArray[np.float64],
        decisions: Whole,
        which: Whole | None = None,
    ) -> None:
        """Fill in `decisions[rows]`, each a direction, an action and a target.

        `views` are observations and masks as in `agents.policy.Views`. `luck` holds three random
        numbers from 0 to 1 for each of the rows, and `which` says which agent plays it.
        """
        seen, known = views[0].shape[1], self.sizes["features"]
        if seen != known:
            raise ValueError(
                f"this agent sees {known} numbers, but this game shows {seen}: it was trained for "
                "another map, team size or version (--map, --heroes)"
            )
        _act(
            self.weights,
            *views,
            rows,
            luck,
            decisions,
            np.zeros_like(rows) if which is None else which,
        )


def together(agents: Sequence[Actor]) -> Actor:
    """Several agents as one, so that a single call lets them all decide."""
    parts = [np.concatenate(part) for part in zip(*(a.weights for a in agents), strict=True)]
    return Actor(agents[0].sizes, tuple(parts))  # type: ignore[arg-type]


def load_actor(checkpoint: Path) -> Actor:
    """The agent in a checkpoint that `torch.save` wrote."""
    with zipfile.ZipFile(checkpoint) as archive:
        name = next(name for name in archive.namelist() if name.endswith("/data.pkl"))
        with archive.open(name) as file:
            state = _Reader(file, archive, name.removesuffix(".pkl")).load()
    policy, parts = state["policy"], []
    for layer in (0, 2, 4):  # an activation follows each of the first two
        weights, bias = (policy[f"actor.{layer}.{part}"] for part in ("weight", "bias"))
        parts += [weights.T[None].copy("C"), bias[None].copy()]
    return Actor(state["sizes"], tuple(parts))


class _Reader(pickle.Unpickler):
    """Tensors become NumPy arrays. What only training needs is left out."""

    def __init__(self, file: Any, archive: zipfile.ZipFile, folder: str) -> None:
        super().__init__(file)
        self.archive, self.folder = archive, folder

    def persistent_load(self, saved: Any) -> Any:
        _, kind, key, _, _ = saved
        return np.frombuffer(self.archive.read(f"{self.folder}/{key}"), kind)

    def find_class(self, module: str, name: str) -> Any:
        if name in STORAGES:
            return STORAGES[name]
        if name == "_rebuild_tensor_v2":
            return _array
        return super().find_class(module, name) if module in KNOWN else lambda *_: None


def _array(
    storage: Any, start: int, shape: tuple[int, ...], strides: tuple[int, ...], *_: Any
) -> Any:
    steps = tuple(step * storage.itemsize for step in strides)
    return np.lib.stride_tricks.as_strided(storage[start:], shape, steps)


@njit(cache=True)
def _act(
    weights: Weights,
    observations: Floats,
    moves: Flags,
    actions: Flags,
    targets: Flags,
    rows: Whole,
    luck: npt.NDArray[np.float64],
    decisions: Whole,
    which: Whole,
) -> None:
    first, first_bias, second, second_bias, last, last_bias = weights
    one, two = np.empty(first.shape[2], np.float32), np.empty(second.shape[2], np.float32)
    logits = np.empty(last.shape[2], np.float32)
    ways, kinds, places = moves.shape[1], actions.shape[1], targets.shape[2]
    for i in range(len(rows)):
        row, agent = rows[i], which[i]
        _linear(observations[row], first[agent], first_bias[agent], one)
        _tanh(one)
        _linear(one, second[agent], second_bias[agent], two)
        _tanh(two)
        _linear(two, last[agent], last_bias[agent], logits)
        action = _draw(logits[ways : ways + kinds], actions[row], luck[i, 1])
        begin = ways + kinds + action * places
        decisions[row, 0] = _draw(logits[:ways], moves[row], luck[i, 0])
        decisions[row, 1] = action
        decisions[row, 2] = _draw(logits[begin : begin + places], targets[row, action], luck[i, 2])


# "contract" only lets the processor multiply and add in one go, with one rounding less.
@njit(cache=True, fastmath={"contract"})
def _linear(seen: Floats, weights: Floats, bias: Floats, out: Floats) -> None:
    """Four inputs in each pass over the outputs. Most observations are zero, and cost nothing."""
    out[:] = bias
    inputs = len(seen)
    for i in range(0, inputs - inputs % 4, 4):
        a, b, c, d = seen[i], seen[i + 1], seen[i + 2], seen[i + 3]
        if a == 0.0 and b == 0.0 and c == 0.0 and d == 0.0:
            continue
        for_a, for_b, for_c, for_d = weights[i], weights[i + 1], weights[i + 2], weights[i + 3]
        for j in range(len(out)):
            out[j] += a * for_a[j] + b * for_b[j] + c * for_c[j] + d * for_d[j]
    for i in range(inputs - inputs % 4, inputs):
        for j in range(len(out)):
            out[j] += seen[i] * weights[i, j]


# Eigen's approximation of tanh for 32 bits, highest power first. Exact to the last digit or two,
# and unlike a call to the C library, the compiler can do eight at a time.
ABOVE = (
    *(-2.76076847742355e-16, 2.00018790482477e-13, -8.60467152213735e-11, 5.12229709037114e-08),
    *(1.48572235717979e-05, 6.37261928875436e-04, 4.89352455891786e-03),
)
BELOW = (1.19825839466702e-06, 1.18534705686654e-04, 2.26843463243900e-03, 4.89352518554385e-03)
FLAT = 7.90531110763549805  # beyond this, tanh is 1 for 32 bits


@njit(cache=True, fastmath={"contract"})
def _tanh(values: Floats) -> None:
    for j in range(len(values)):
        x = min(max(values[j], np.float32(-FLAT)), np.float32(FLAT))
        square, above, below = x * x, np.float32(0.0), np.float32(0.0)
        for factor in ABOVE:
            above = above * square + np.float32(factor)
        for factor in BELOW:
            below = below * square + np.float32(factor)
        values[j] = x * above / below


@njit(cache=True)
def _draw(logits: Floats, allowed: Flags, luck: float) -> int:
    """One of the allowed choices, as likely as the network wants it."""
    highest = -np.inf
    for i in range(len(logits)):
        if allowed[i]:
            highest = max(highest, logits[i])
    total = 0.0
    for i in range(len(logits)):
        if allowed[i]:
            total += math.exp(logits[i] - highest)
    left, choice = luck * total, 0
    for i in range(len(logits)):
        if allowed[i]:
            choice = i
            left -= math.exp(logits[i] - highest)
            if left < 0.0:
                break
    return choice
