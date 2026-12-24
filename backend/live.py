"""One match that is played tick by tick, with a controller for each hero."""

from collections.abc import Sequence

import numpy as np

from backend.human import Human
from backend.players import Controller
from environment.seat import Seat
from simulation import COMMAND, DECISION_TICKS, MatchConfig, new_match, step
from simulation.replay import Recorder


class LiveMatch:
    def __init__(
        self,
        names: tuple[str, ...],
        controllers: Sequence[Controller],
        seed: int,
        config: MatchConfig | None = None,
    ) -> None:
        self.names, self.controllers, self.seed = names, controllers, seed
        self.match = new_match(config or MatchConfig(), seed)
        self.seats = [Seat(self.match, slot) for slot in range(len(controllers))]
        self.commands = np.zeros(len(controllers), COMMAND)
        self.recorder = Recorder(names, seed, self.match.config)

    def tick(self) -> None:
        """Play one tick. Bots and agents decide as often as in training, people at any time."""
        for seat, decide in zip(self.seats, self.controllers, strict=True):
            if self.match.tick % DECISION_TICKS == 0 or isinstance(decide, Human):
                decide(self.match, seat, self.seed, self.commands[seat.slot])
        step(self.match, self.commands)
        self.recorder.add(self.match, self.commands)
