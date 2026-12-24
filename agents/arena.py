"""Let two bots play a match."""

import numpy as np

from agents.scripted import Bot
from simulation import (
    COMMAND,
    DECISION_TICKS,
    MatchConfig,
    MatchState,
    Outcome,
    Team,
    new_match,
    step,
)


def play_match(blue: Bot, red: Bot, seed: int, config: MatchConfig | None = None) -> MatchState:
    """Play to the end and return the final state."""
    state = new_match(config or MatchConfig(), seed)
    players = (blue, red)
    # Separate streams, so that what one bot draws never changes what the other one draws.
    randoms = [np.random.default_rng((seed, team)) for team in Team]
    commands = np.zeros(len(players), COMMAND)
    while state.outcome == Outcome.ONGOING:
        if state.tick % DECISION_TICKS == 0:
            for slot, bot in enumerate(players):
                bot(state.entities, state.rules, state.tick, slot, randoms[slot], commands[slot])
        step(state, commands)
    return state
