"""One match that is played tick by tick, with a controller for each hero."""

from collections.abc import Sequence

import numpy as np

from backend.players import Controller
from environment.seat import Seat
from simulation import COMMAND, DECISION_TICKS, MatchConfig, new_match, step


class LiveMatch:
    def __init__(
        self,
        names: Sequence[str],
        controllers: Sequence[Controller],
        seed: int,
        config: MatchConfig | None = None,
    ) -> None:
        self.names, self.controllers, self.seed = names, controllers, seed
        self.match = new_match(config or MatchConfig(), seed)
        self.seats = [Seat(self.match, slot) for slot in range(len(controllers))]
        self.commands = np.zeros(len(controllers), COMMAND)

    def tick(self) -> None:
        """Play one tick. Everyone decides at the same moments as in training."""
        if self.match.tick % DECISION_TICKS == 0:
            for seat, decide in zip(self.seats, self.controllers, strict=True):
                decide(self.match, seat, self.seed, self.commands[seat.slot])
        step(self.match, self.commands)
