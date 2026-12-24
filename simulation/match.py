"""One match: create it from a config and a seed, then advance it one tick at a time."""

import hashlib
from dataclasses import dataclass

import numpy as np

from simulation.config import MatchConfig, UnitStats, to_ticks
from simulation.contracts import COMMAND, ENTITY, Kind, Outcome, Records, Team
from simulation.kernel import advance

HEROES = len(Team)  # one hero per team


@dataclass(slots=True)
class MatchState:
    """The complete game state. Heroes come first: commands[i] drives entities[i]."""

    config: MatchConfig
    entities: Records
    tick: int = 0
    outcome: Outcome = Outcome.ONGOING


def new_match(config: MatchConfig, seed: int) -> MatchState:
    """Set up a match. The seed only places the heroes; no later tick uses randomness."""
    jitter_x, jitter_y = np.random.default_rng(seed).uniform(-1.0, 1.0, 2) * config.spawn_jitter
    red_layout = [
        (Kind.HERO, config.hero, config.hero_spawn_x + jitter_x, jitter_y),
        (Kind.TOWER, config.tower, config.tower_x, 0.0),
        (Kind.BASE, config.base, config.base_x, 0.0),
    ]
    entities = np.zeros(len(red_layout) * len(Team), ENTITY)
    for i, (kind, stats, x, y) in enumerate(red_layout):
        for team, side in ((Team.BLUE, -1.0), (Team.RED, 1.0)):
            _place(entities[i * len(Team) + team], kind, team, stats, side * x, side * y)
    return MatchState(config, entities)


def _place(unit: np.void, kind: Kind, team: Team, stats: UnitStats, x: float, y: float) -> None:
    unit["kind"], unit["team"], unit["x"], unit["y"] = kind, team, x, y
    unit["hp"] = unit["max_hp"] = stats.max_hp
    unit["mana"] = unit["max_mana"] = stats.max_mana
    unit["radius"], unit["move_speed"] = stats.radius, stats.move_speed
    unit["attack_damage"], unit["attack_range"] = stats.attack_damage, stats.attack_range
    unit["attack_period"] = to_ticks(stats.attack_period)


def step(state: MatchState, commands: Records) -> None:
    """Advance the match by one tick in place. Bad commands raise and leave it unchanged."""
    if state.outcome != Outcome.ONGOING:
        raise RuntimeError(f"the match is over: {state.outcome.name}")
    if commands.dtype != COMMAND or commands.shape != (HEROES,):
        raise ValueError(
            f"expected {HEROES} COMMAND records, got {commands.shape} {commands.dtype}"
        )
    config = state.config
    outcome = advance(state.entities, commands, config.half_length, config.half_width)
    state.tick += 1
    if outcome == Outcome.ONGOING and state.tick >= to_ticks(config.time_limit):
        outcome = Outcome.DRAW
    state.outcome = Outcome(outcome)


def state_hash(state: MatchState) -> str:
    """Fingerprint of everything that changes during a match, for replay and determinism checks."""
    digest = hashlib.blake2b(state.entities.tobytes(), digest_size=16)
    digest.update(np.array([state.tick, state.outcome], "i8").tobytes())
    return digest.hexdigest()
