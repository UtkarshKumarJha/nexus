"""What happened during a tick, written down in order."""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.contracts import Records

type Log = tuple[Records, npt.NDArray[np.int64]]  # (events, how many are used)


@njit(cache=True)
def emit(log: Log, kind: int, source: int, target: int, amount: float, action: int = 0) -> None:
    events, used = log
    if used[0] == len(events):
        raise RuntimeError("the event buffer is full")
    event = events[used[0]]
    event["kind"], event["source"], event["target"], event["amount"] = kind, source, target, amount
    event["action"] = action
    used[0] += 1
