"""The authoritative NEXUS game. Imports nothing from rendering, networking or learning code."""

import simulation.compiled  # noqa: F401  # first: it decides where compiled code is kept
from simulation.config import (
    DECISION_TICKS,
    DT,
    TICKS_PER_SECOND,
    MatchConfig,
    UnitStats,
    rules_record,
    to_ticks,
)
from simulation.contracts import (
    COMMAND,
    ENTITY,
    EVENT,
    PROJECTILE,
    Action,
    EventKind,
    Kind,
    Outcome,
    Team,
)
from simulation.match import MatchState, new_match, state_hash, step

__all__ = [
    "COMMAND",
    "DECISION_TICKS",
    "DT",
    "ENTITY",
    "EVENT",
    "PROJECTILE",
    "TICKS_PER_SECOND",
    "Action",
    "EventKind",
    "Kind",
    "MatchConfig",
    "MatchState",
    "Outcome",
    "Team",
    "UnitStats",
    "new_match",
    "rules_record",
    "state_hash",
    "step",
    "to_ticks",
]
