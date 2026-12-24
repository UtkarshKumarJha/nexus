"""One hero's side of a single match, in ordinary Python: what it sees, may do, and orders."""

from collections.abc import Sequence
from typing import NamedTuple

import numpy as np
import numpy.typing as npt

from environment.actions import MOVES, find_masks, give_order
from environment.observation import feature_names, find_rows, observe, row_names
from simulation import Action, MatchState
from simulation.vision import visible


class View(NamedTuple):
    observation: npt.NDArray[np.float32]
    moves: npt.NDArray[np.bool_]  # which directions are possible
    actions: npt.NDArray[np.bool_]
    targets: npt.NDArray[np.bool_]  # by action: which enemy rows are possible


class Seat:
    def __init__(self, match: MatchState, slot: int) -> None:
        units, self.slot = match.entities, slot
        self.team = int(units["team"][slot])
        self.features = len(feature_names(units, slot))
        self.enemies = np.zeros(len(row_names(units, slot, 1 - self.team)), np.int64)
        self.allies = np.zeros(len(row_names(units, slot, self.team)), np.int64)

    def look(self, match: MatchState) -> View:
        """What the hero sees and may do now. `order` refers to the enemies seen here."""
        units, slot, tick = match.entities, self.slot, match.tick
        seen = visible(units, match.rules, self.team)
        find_rows(units, seen, slot, 1 - self.team, self.enemies)
        find_rows(units, seen, slot, self.team, self.allies)
        view = View(
            np.zeros(self.features, np.float32),
            np.zeros(len(MOVES), np.bool_),
            np.zeros(len(Action), np.bool_),
            np.zeros((len(Action), len(self.enemies)), np.bool_),
        )
        known = seen, self.enemies, self.allies
        observe(units, match.projectiles, match.rules, tick, slot, *known, view.observation)
        find_masks(units, match.rules, tick, slot, self.enemies, *view[1:])
        return view

    def order(self, match: MatchState, choice: Sequence[int], command: np.void) -> None:
        """Turn a choice of direction, action and target into the hero's command."""
        move, action, target = choice
        give_order(match.entities, self.slot, self.enemies, move, action, target, command)
