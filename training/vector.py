"""Many matches at once, in compiled code on several threads.

The game, observations, masks and rewards are the same functions that `NexusLane` uses. Matches do
not influence each other, so the number of threads never changes a result.
"""

from collections.abc import Sequence
from enum import IntEnum

import numpy as np
import numpy.typing as npt
from numba import njit, prange

from agents.scripted import idle, pusher, random
from environment.actions import MOVES, find_masks, give_order
from environment.observation import feature_names, find_rows, observe, row_names
from environment.rewards import HINTS, PARTS, reward, standing
from simulation import (
    COMMAND,
    DECISION_TICKS,
    EVENT,
    Action,
    MatchConfig,
    Outcome,
    Team,
    new_match,
)
from simulation.contracts import Records
from simulation.kernel import advance
from simulation.match import MAX_EVENTS

type Array = npt.NDArray[np.generic]

SEATS = len(Team)


class Player(IntEnum):
    """Who sits in a seat. Everyone but the learner is a scripted bot."""

    LEARNER = 0
    IDLE = 1
    RANDOM = 2
    PUSHER = 3


class Matches:
    """`count` matches that start again as soon as they end.

    Arrays are indexed by match and seat. After `step`, the views describe the moment of the next
    decision, `over` marks matches that ended during the step, and `outcomes` tells how.
    """

    def __init__(
        self,
        players: Sequence[tuple[Player, Player]],
        seed: int,
        config: MatchConfig | None = None,
        discount: float = 0.995,
    ) -> None:
        self.config = config or MatchConfig()
        self.discount = discount
        self.players = np.array(players, np.int64)
        self._seeds = np.random.default_rng(seed)

        count, example = len(players), new_match(self.config, 0)
        units = example.entities
        targets, allies = len(row_names(units, 0, 1)), len(row_names(units, 0, 0))
        self.wave = example.wave
        # One record in an array: numba cannot pass a bare record into a parallel loop.
        self._rules = np.array([example.rules])
        self.entities = np.zeros((count, len(units)), units.dtype)
        self.projectiles = np.zeros((count, SEATS), example.projectiles.dtype)
        self.ticks = np.zeros(count, np.int64)
        self.seeds = np.zeros(count, np.int64)
        self.outcomes = np.zeros(count, np.int64)

        self.observations = np.zeros((count, SEATS, len(feature_names(units))), np.float32)
        self.move_masks = np.zeros((count, SEATS, len(MOVES)), np.bool_)
        self.action_masks = np.zeros((count, SEATS, len(Action)), np.bool_)
        self.target_masks = np.zeros((count, SEATS, len(Action), targets), np.bool_)
        self.reward_parts = np.zeros((count, SEATS, len(PARTS)))
        self._rows = np.zeros((count, SEATS, targets + allies), np.int64)
        for match in range(count):
            self._restart(match)
        self._look()

    def step(self, decisions: npt.NDArray[np.int64]) -> npt.NDArray[np.bool_]:
        """Play one decision, shape (match, seat, 3), in every match. Returns which ended."""
        _play(
            self.entities,
            self.projectiles,
            self.wave,
            self._rules,
            self.ticks,
            self.seeds,
            self.outcomes,
            self.players,
            decisions,
            self._rows,
            self.discount,
            self.reward_parts,
        )
        over: npt.NDArray[np.bool_] = self.outcomes != Outcome.ONGOING
        for match in np.flatnonzero(over):
            self._restart(int(match))
        self._look()
        return over

    def _restart(self, match: int) -> None:
        seed = int(self._seeds.integers(2**63))
        self.seeds[match], self.ticks[match] = seed, 0
        self.entities[match] = new_match(self.config, seed).entities
        self.projectiles[match] = np.zeros(SEATS, self.projectiles.dtype)

    def _look(self) -> None:
        _look(
            self.entities,
            self.projectiles,
            self._rules,
            self.ticks,
            self._rows,
            self.observations,
            self.move_masks,
            self.action_masks,
            self.target_masks,
        )


# The parallel loops only call an ordinary function per match: numba would otherwise try to run the
# small arrays inside the loop body in parallel as well, and fails for records.
@njit(parallel=True)
def _play(
    entities: Records,
    projectiles: Records,
    wave: Records,
    rules: Records,
    ticks: Array,
    seeds: Array,
    outcomes: Array,
    players: Array,
    decisions: Array,
    rows: Array,
    discount: float,
    parts: Array,
) -> None:
    for i in prange(len(entities)):
        outcomes[i], ticks[i] = _play_one(
            entities[i],
            projectiles[i],
            wave,
            rules[0],
            ticks[i],
            seeds[i],
            players[i],
            decisions[i],
            rows[i],
            discount,
            parts[i],
        )


@njit
def _play_one(
    units: Records,
    projectiles: Records,
    wave: Records,
    rules: np.void,
    tick: int,
    seed: int,
    players: Array,
    decisions: Array,
    rows: Array,
    discount: float,
    parts: Array,
) -> tuple[Outcome, int]:
    """One decision of both seats, held for DECISION_TICKS. Returns the outcome and the tick."""
    commands, events = np.zeros(SEATS, COMMAND), np.zeros(MAX_EVENTS, EVENT)
    before, after = np.zeros((SEATS, len(HINTS))), np.zeros((SEATS, len(HINTS)))
    for seat in range(SEATS):
        _choose(
            units,
            rules,
            tick,
            seed,
            seat,
            players[seat],
            decisions[seat],
            rows[seat],
            commands[seat],
        )
        standing(units, seat, before[seat])
    outcome = Outcome.ONGOING
    for _ in range(DECISION_TICKS):
        outcome, _used = advance(units, projectiles, wave, commands, events, rules, tick)
        tick += 1
        if outcome == Outcome.ONGOING and tick >= rules["time_limit"]:
            outcome = Outcome.DRAW
        if outcome != Outcome.ONGOING:
            break
    for seat in range(SEATS):
        standing(units, seat, after[seat])
        reward(before[seat], after[seat], outcome, seat, discount, parts[seat])
    return outcome, tick


@njit
def _choose(
    units: Records,
    rules: np.void,
    tick: int,
    seed: int,
    seat: int,
    player: int,
    decision: Array,
    rows: Array,
    command: np.void,
) -> None:
    if player == Player.LEARNER:
        give_order(units, seat, rows, decision[0], decision[1], decision[2], command)
    elif player == Player.IDLE:
        idle(units, rules, tick, seat, seed, command)
    elif player == Player.RANDOM:
        random(units, rules, tick, seat, seed, command)
    else:
        pusher(units, rules, tick, seat, seed, command)


@njit(parallel=True)
def _look(
    entities: Records,
    projectiles: Records,
    rules: Records,
    ticks: Array,
    rows: Array,
    observations: Array,
    moves: Array,
    actions: Array,
    targets: Array,
) -> None:
    for i in prange(len(entities)):
        _look_one(
            entities[i],
            projectiles[i],
            rules[0],
            ticks[i],
            rows[i],
            observations[i],
            moves[i],
            actions[i],
            targets[i],
        )


@njit
def _look_one(
    units: Records,
    projectiles: Records,
    rules: np.void,
    tick: int,
    rows: Array,
    observations: Array,
    moves: Array,
    actions: Array,
    targets: Array,
) -> None:
    enemies = targets.shape[2]
    for seat in range(SEATS):
        foes, friends = rows[seat, :enemies], rows[seat, enemies:]
        find_rows(units, seat, 1 - seat, foes)
        find_rows(units, seat, seat, friends)
        observe(units, projectiles, rules, tick, seat, foes, friends, observations[seat])
        find_masks(units, rules, tick, seat, foes, moves[seat], actions[seat], targets[seat])
