"""Many matches at once, in compiled code on several threads.

The game, observations, masks and rewards are the same functions that `NexusLane` uses. Matches do
not influence each other, so the number of threads never changes a result.
"""

from collections.abc import Sequence
from dataclasses import replace
from enum import IntEnum
from typing import Any

import numpy as np
import numpy.typing as npt
from numba import njit, prange

from agents.scripted import hunter, idle, pusher, random
from environment.actions import MOVES, find_masks, give_order, read_order
from environment.observation import feature_names, find_rows, observe, row_names
from environment.rewards import (
    ACHIEVEMENTS,
    HINTS,
    NEVER,
    PARTS,
    PRICES,
    WEAK,
    abilities,
    compete,
    defending,
    following_up,
    outnumbering,
    points,
    pushing,
    recovery,
    refill,
    reward,
    shopping,
    standing,
    teamwork,
    thrift,
)
from simulation import (
    COMMAND,
    DECISION_TICKS,
    EVENT,
    Action,
    Kind,
    MatchConfig,
    Outcome,
    Team,
    new_match,
)
from simulation.config import DT, HEROES
from simulation.contracts import Records
from simulation.kernel import advance
from simulation.match import MAX_EVENTS
from simulation.movement import at_home
from simulation.vision import visible
from training.telemetry import ASSISTS, STATS, record

type Array = npt.NDArray[np.generic]

TEAMS = len(Team)
STATE = ("entities", "projectiles", "ticks", "seeds", "outcomes", "stats", "hurt", "debts")


class Player(IntEnum):
    """Who sits in a seat. Networks play for LEARNER and PAST, scripted bots for the others."""

    LEARNER = 0
    IDLE = 1
    RANDOM = 2
    PUSHER = 3
    HUNTER = 4
    PAST = 5  # an earlier version of the learner


class Rewards(IntEnum):
    """What the learner is paid for, besides winning. See environment/rewards.py."""

    HINTS = 0
    POINTS = 1  # fixed prices for achievements
    CONTEST = 2  # the same, minus what the enemies achieved
    STAKES = 3  # points, and own deaths and lost buildings cost some
    CAREFUL = 4  # contest, and what helps to win: tower damage, going home when low, abilities
    WISE = 5  # careful, and weak heroes first, defence, fair odds, no idle time, no waste


HELD_OUT = Player.HUNTER  # only for evaluation: training against it would spoil the evidence


class Matches:
    """`count` matches that start again as soon as they end.

    `players` names who plays the blue and who the red heroes of each match. Arrays are indexed by
    match and seat. Seat i drives entity i, so even seats are blue and odd seats red. After `step`,
    the views describe the moment of the next decision, `over` marks matches that ended during the
    step, `outcomes` tells how, and `final_stats` what every hero did in them.
    """

    def __init__(
        self,
        players: Sequence[tuple[Player, Player]],
        seed: int,
        config: MatchConfig | None = None,
        discount: float = 0.995,
        rewards: Rewards = Rewards.HINTS,
        mixed: bool = False,
    ) -> None:
        self.config = config or MatchConfig()
        self.mixed = mixed  # every match draws the heroes of both teams by chance
        self.discount, self.rewards = discount, rewards
        self.home = 0.0  # reward for each second at home, for beginners: training/run.py
        self.on_time = 1.0  # what a win on time is worth, if a destroyed base is worth 1
        self.kill = PRICES[ACHIEVEMENTS.index("kills")]  # points, on trial in training
        self.together = 1.0  # share of the rewards for teamwork that is paid
        self.players = np.tile(np.array(players, np.int64), self.config.heroes_per_team)
        self._seeds = np.random.default_rng(seed)

        count, example = len(players), new_match(self.config, 0)
        seats = len(example.projectiles)
        units = example.entities
        targets, allies = len(row_names(units, 0, 1)), len(row_names(units, 0, 0))
        self.wave = example.wave
        # One record in an array: numba cannot pass a bare record into a parallel loop.
        self._rules = np.array([example.rules])
        self.entities = np.zeros((count, len(units)), units.dtype)
        self.projectiles = np.zeros((count, seats), example.projectiles.dtype)
        self.ticks = np.zeros(count, np.int64)
        self.seeds = np.zeros(count, np.int64)
        self.outcomes = np.zeros(count, np.int64)
        self.stats = np.zeros((count, seats, len(STATS)))
        self.final_stats = np.zeros_like(self.stats)
        # When each hero last hurt each unit, for the rewards of teams.
        self.hurt = np.full((count, len(units), seats), NEVER, np.int64)
        # What can be won back from minions at a building of their enemies, for `wise` rewards.
        self.debts = np.zeros((count, len(units)))

        self.observations = np.zeros((count, seats, len(feature_names(units))), np.float32)
        self.move_masks = np.zeros((count, seats, len(MOVES)), np.bool_)
        self.action_masks = np.zeros((count, seats, len(Action)), np.bool_)
        self.target_masks = np.zeros((count, seats, len(Action), targets), np.bool_)
        self.reward_parts = np.zeros((count, seats, len(PARTS)))
        self._rows = np.zeros((count, seats, targets + allies), np.int64)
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
            int(self.rewards),
            self.home,
            self.on_time,
            self.kill,
            self.together,
            self.reward_parts,
            self.stats,
            self.hurt,
            self.debts,
        )
        over: npt.NDArray[np.bool_] = self.outcomes != Outcome.ONGOING
        for match in np.flatnonzero(over):
            self.final_stats[match] = self.stats[match]
            self._restart(int(match))
        self._look()
        return over

    def advice(self) -> npt.NDArray[np.int64]:
        """What the pusher would decide now in every seat, shape (match, seat, 3)."""
        decisions = np.zeros((*self.players.shape, 3), np.int64)
        _advise(
            self.entities,
            self._rules,
            self.ticks,
            self.seeds,
            self._rows,
            self.action_masks,
            self.target_masks,
            decisions,
        )
        return decisions

    def state(self) -> dict[str, Any]:
        """Everything needed to continue exactly here, as plain numbers and arrays."""
        return {name: getattr(self, name).copy() for name in STATE} | {
            "random": self._seeds.bit_generator.state
        }

    def restore(self, state: dict[str, Any]) -> None:
        """Continue from what `state` returned, for matches made with the same settings."""
        for name in STATE:
            if name in state:  # older runs had no `hurt` or `debts`
                getattr(self, name)[:] = state[name]
        self._seeds.bit_generator.state = state["random"]
        self._look()

    def _restart(self, match: int) -> None:
        seed = int(self._seeds.integers(2**63))
        self.seeds[match], self.ticks[match], self.stats[match] = seed, 0, 0.0
        self.hurt[match], self.debts[match] = NEVER, 0.0
        config = self.config
        if self.mixed:
            blue, red = self._seeds.choice([*HEROES], (2, config.heroes_per_team)).tolist()
            config = replace(config, roster=tuple(blue), red_roster=tuple(red))
        self.entities[match] = new_match(config, seed).entities
        self.projectiles[match] = np.zeros(self.projectiles.shape[1], self.projectiles.dtype)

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
@njit(parallel=True, cache=True)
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
    rewards: int,
    home: float,
    on_time: float,
    kill: float,
    together: float,
    parts: Array,
    stats: Array,
    hurt: Array,
    debts: Array,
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
            rewards,
            home,
            on_time,
            kill,
            together,
            parts[i],
            stats[i],
            hurt[i],
            debts[i],
        )


@njit(cache=True)
def _base_fell(units: Records) -> bool:
    for unit in units:
        if unit["kind"] == Kind.BASE and unit["hp"] <= 0.0:
            return True
    return False


@njit(cache=True)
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
    rewards: int,
    home: float,
    on_time: float,
    kill: float,
    together: float,
    parts: Array,
    stats: Array,
    hurt: Array,
    debts: Array,
) -> tuple[Outcome, int]:
    """One decision of every seat, held for DECISION_TICKS. Returns the outcome and the tick."""
    seats = len(players)
    commands, events = np.zeros(seats, COMMAND), np.zeros(MAX_EVENTS, EVENT)
    before, after = np.zeros((seats, len(HINTS))), np.zeros((seats, len(HINTS)))
    earned, own = np.zeros((seats, len(ACHIEVEMENTS))), np.zeros((seats, len(ACHIEVEMENTS)))
    hp, mana, shields = units["hp"][:seats].copy(), units["mana"][:seats].copy(), np.zeros(seats)
    careful, wise = rewards in (Rewards.CAREFUL, Rewards.WISE), rewards == Rewards.WISE
    for seat in range(seats):
        standing(units, rules, seat, before[seat])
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
    outcome, weak = Outcome.ONGOING, WEAK if wise else 0.0
    for _ in range(DECISION_TICKS):
        shields[:] = units["shield"][:seats]
        outcome, used = advance(units, projectiles, wave, commands, events, rules, tick)
        record(units, commands, events, used, rules, stats)
        points(units, events, used, rewards == Rewards.STAKES, earned, kill, weak)
        if careful:
            abilities(units, events, used, rules, tick, shields, earned)
        if seats > 2:
            teamwork(units, events, used, tick, hurt, stats[:, ASSISTS], earned, own, together)
        if wise:
            defending(units, events, used, debts, own)
            thrift(units, events, used, rules, own)
            if seats > 2:
                outnumbering(units, events, used, tick, hurt, earned, own)
        pushing(units, events, used, own)
        following_up(units, events, used, rules, own)
        shopping(events, used, rules, own)
        tick += 1
        if outcome != Outcome.ONGOING:
            break
    if careful or rewards == Rewards.CONTEST:
        compete(units, earned)
    if careful:
        earned += own
        for seat in range(seats):
            earned[seat, 2] += recovery(units[seat], hp[seat], rules)
            if wise:
                earned[seat, 2] += refill(units[seat], hp[seat], mana[seat], rules)
    late = outcome != Outcome.ONGOING and not _base_fell(units)
    for seat in range(seats):
        standing(units, rules, seat, after[seat])
        reward(before[seat], after[seat], outcome, units[seat]["team"], discount, parts[seat])
        if late:
            parts[seat, 0] *= on_time
        if rewards != Rewards.HINTS:
            parts[seat, 1:] = earned[seat]
        if units[seat]["hp"] > 0.0 and at_home(units[seat], rules):
            parts[seat, 3] += home * DECISION_TICKS * DT
    return outcome, tick


@njit(cache=True)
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
    if player in (Player.LEARNER, Player.PAST):
        give_order(units, seat, rows, decision[0], decision[1], decision[2], command)
    elif player == Player.IDLE:
        idle(units, rules, tick, seat, seed, command)
    elif player == Player.RANDOM:
        random(units, rules, tick, seat, seed, command)
    elif player == Player.PUSHER:
        pusher(units, rules, tick, seat, seed, command)
    else:
        hunter(units, rules, tick, seat, seed, command)


@njit(parallel=True, cache=True)
def _advise(
    entities: Records,
    rules: Records,
    ticks: Array,
    seeds: Array,
    rows: Array,
    actions: Array,
    targets: Array,
    decisions: Array,
) -> None:
    for i in prange(len(entities)):
        _advise_one(
            entities[i],
            rules[0],
            ticks[i],
            seeds[i],
            rows[i],
            actions[i],
            targets[i],
            decisions[i],
        )


@njit(cache=True)
def _advise_one(
    units: Records,
    rules: np.void,
    tick: int,
    seed: int,
    rows: Array,
    actions: Array,
    targets: Array,
    decisions: Array,
) -> None:
    commands = np.zeros(len(decisions), COMMAND)
    for seat in range(len(decisions)):
        pusher(units, rules, tick, seat, seed, commands[seat])
        enemies = rows[seat, : targets.shape[2]]
        read_order(
            units, seat, enemies, actions[seat], targets[seat], commands[seat], decisions[seat]
        )


@njit(parallel=True, cache=True)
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


@njit(cache=True)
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
    seen = np.zeros((TEAMS, len(units)), np.bool_)
    for team in range(TEAMS):
        seen[team] = visible(units, rules, team)
    for seat in range(len(rows)):
        foes, friends, team = rows[seat, :enemies], rows[seat, enemies:], units[seat]["team"]
        find_rows(units, seen[team], seat, 1 - team, foes)
        find_rows(units, seen[team], seat, team, friends)
        known = seen[team], foes, friends
        observe(units, projectiles, rules, tick, seat, *known, observations[seat])
        find_masks(units, rules, tick, seat, foes, moves[seat], actions[seat], targets[seat])
