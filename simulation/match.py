"""One match: create it from a config and a seed, then advance it one tick at a time."""

import hashlib
from dataclasses import dataclass

import numpy as np

from simulation.config import MatchConfig, UnitStats, rules_record, to_ticks
from simulation.contracts import (
    COMMAND,
    ENTITY,
    EVENT,
    PROJECTILE,
    Kind,
    Outcome,
    Records,
    Team,
)
from simulation.kernel import advance

HEROES = len(Team)  # one hero per team
MAX_EVENTS = 128  # in one tick; far more than every unit attacking and dying at once


@dataclass(slots=True)
class MatchState:
    """The complete game state. Heroes come first: commands[i] drives entities[i]."""

    config: MatchConfig
    rules: np.void
    entities: Records
    projectiles: Records  # projectiles[i] belongs to entities[i]
    events: Records  # what happened during the last tick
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
    projectiles = np.zeros(HEROES, PROJECTILE)
    return MatchState(config, rules_record(config), entities, projectiles, np.zeros(0, EVENT))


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
    events = np.zeros(MAX_EVENTS, EVENT)
    outcome, used = advance(
        state.entities, state.projectiles, commands, events, state.rules, state.tick
    )
    state.events = events[:used]
    state.tick += 1
    if outcome == Outcome.ONGOING and state.tick >= state.rules["time_limit"]:
        outcome = Outcome.DRAW
    state.outcome = Outcome(outcome)


def state_hash(state: MatchState) -> str:
    """Fingerprint of everything that changes during a match, for replay and determinism checks."""
    digest = hashlib.blake2b(state.entities.tobytes(), digest_size=16)
    digest.update(state.projectiles.tobytes())
    digest.update(np.array([state.tick, state.outcome], "i8").tobytes())
    return digest.hexdigest()
