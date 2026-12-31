"""One match: create it from a config and a seed, then advance it one tick at a time."""

import hashlib
from dataclasses import dataclass

import numpy as np
from numba import njit

from simulation.config import HEROES, RULES, MatchConfig, UnitStats, rules_record, to_ticks
from simulation.contracts import (
    COMMAND,
    ENTITY,
    EVENT,
    NEUTRAL,
    PROJECTILE,
    Kind,
    Outcome,
    Records,
    Team,
)
from simulation.kernel import advance
from simulation.lanes import lane_centre, lane_y, river_x
from simulation.minions import place_beside

MAX_EVENTS = 512  # in one tick; far more than every unit attacking and dying at once
FILE, RANK = 1.1, 1.6  # between minions that march side by side, and one behind the other


@dataclass(slots=True)
class MatchState:
    """The complete game state.

    Heroes come first: commands[i] drives entities[i]. Even slots are blue and odd slots red, for
    all units, and slot ^ 1 is a unit's mirror image.
    """

    config: MatchConfig
    rules: np.void
    entities: Records
    projectiles: Records  # projectiles[i] belongs to entities[i]
    wave: Records  # red's minions as they appear; blue's are the mirror image
    events: Records  # what happened during the last tick
    tick: int = 0
    outcome: Outcome = Outcome.ONGOING


def new_match(config: MatchConfig, seed: int) -> MatchState:
    """Set up a match. The seed only places the heroes; no later tick uses randomness."""
    size = config.heroes_per_team
    jitter_x, jitter_y = np.random.default_rng(seed).uniform(-1.0, 1.0, 2) * config.spawn_jitter
    heroes = [(config.lineup(Team.BLUE)[i], config.lineup(Team.RED)[i]) for i in range(size)]
    # Teammates start side by side, two body widths apart.
    widest = max(config.stats_of(hero).radius for pair in heroes for hero in pair)
    rows = 4.0 * widest * (np.arange(size) - (size - 1) / 2)
    red_layout = [
        *((Kind.HERO, config.hero, config.hero_spawn_x + jitter_x, jitter_y + y) for y in rows),
        *((Kind.TOWER, config.tower, config.tower_x, y) for y in lane_centres(config)),
        (Kind.BASE, config.base, config.base_x, 0.0),
    ]
    buildings_and_heroes = len(red_layout) * len(Team)
    wave_size = config.melee_per_wave + config.ranged_per_wave
    minions = config.waves_at_once * wave_size * config.lanes * len(Team)
    creatures = _creatures(config)
    entities = np.zeros(buildings_and_heroes + minions + len(creatures), ENTITY)
    entities["target"] = entities["cracked_by"] = entities["shield_by"] = -1
    entities["kind"][buildings_and_heroes:] = Kind.MINION  # free slots until a wave spawns
    entities["team"][buildings_and_heroes:] = np.arange(minions + len(creatures)) % len(Team)
    entities[buildings_and_heroes + minions :] = creatures
    for i, (kind, stats, x, y) in enumerate(red_layout):
        for team, side in ((Team.BLUE, -1.0), (Team.RED, 1.0)):
            slot = i * len(Team) + team
            if kind == Kind.HERO:
                stats = config.stats_of(heroes[i][team])
                entities["hero"][slot] = HEROES[heroes[i][team]]
            _place(entities[slot], kind, team, stats, side * x, side * y)
    # As strong for each hero as in a duel. Otherwise a team that rushes one lane wins in a minute.
    buildings = np.isin(entities["kind"], (Kind.TOWER, Kind.BASE))
    entities["hp"][buildings] *= size
    entities["max_hp"][buildings] *= size
    entities["gold"][: 2 * size] = config.start_gold
    return MatchState(
        config,
        rules_record(config),
        entities,
        np.zeros(config.heroes_per_team * len(Team), PROJECTILE),
        _wave(config),
        np.zeros(0, EVENT),
    )


def _wave(config: MatchConfig) -> Records:
    """In every lane, a row of melee minions side by side, and the ranged ones behind them."""
    rows = (config.melee, config.melee_per_wave, 0.0), (config.ranged, config.ranged_per_wave, RANK)
    places = [
        (stats, behind, (number - (many - 1) / 2) * FILE)
        for stats, many, behind in rows
        for number in range(many)
    ]
    lanes, rules = lane_centres(config), rules_record(config)
    wave = np.zeros(len(places) * len(lanes), ENTITY)
    for i, unit in enumerate(wave):
        lane, (stats, behind, beside) = lanes[i // len(places)], places[i % len(places)]
        _place(unit, Kind.MINION, Team.RED, stats, config.wave_x + behind, 0.0)
        unit["lane"], unit["lane_y"] = lane, beside
        unit["y"] = lane_y(lane, unit["x"], rules) + place_beside(unit, rules)
    return wave


def _creatures(config: MatchConfig) -> Records:
    """Creatures in pairs of mirror images: in slot order, one at (x, y) and one at (-x, -y)."""
    between = config.lane_gap / 2
    homes = [
        (Kind.CAMP, config.camp, config.camp_x, between),
        (Kind.CAMP, config.camp, config.camp_x, -between),
        (Kind.WARDEN, config.warden, river_x(between), between),
    ]
    creatures = np.zeros(len(homes) * 2 * config.jungle, ENTITY)
    for i, unit in enumerate(creatures):
        kind, stats, x, y = homes[i // 2]
        flip = -1.0 if i % 2 == 0 else 1.0
        _place(unit, kind, NEUTRAL, stats, flip * x, flip * y)
        unit["home_x"], unit["home_y"], unit["target"] = flip * x, flip * y, -1
        if kind == Kind.WARDEN:
            unit["hp"], unit["respawn_at"] = 0.0, to_ticks(config.warden_first)
    return creatures


def lane_centres(config: MatchConfig) -> list[float]:
    """The middle of each lane, in red's order."""
    rules = rules_record(config)
    return [lane_centre(number, 1.0, rules) for number in range(config.lanes)]


def _place(unit: np.void, kind: Kind, team: int, stats: UnitStats, x: float, y: float) -> None:
    unit["kind"], unit["team"], unit["x"], unit["y"] = kind, team, x, y
    unit["hp"] = unit["max_hp"] = stats.max_hp
    unit["mana"] = unit["max_mana"] = stats.max_mana
    unit["radius"], unit["move_speed"] = stats.radius, stats.move_speed
    unit["attack_damage"], unit["attack_range"] = stats.attack_damage, stats.attack_range
    unit["attack_period"] = to_ticks(stats.attack_period)
    unit["bounty"], unit["prize"] = stats.bounty, stats.gold
    unit["cracked_by"] = unit["shield_by"] = -1
    unit["level"] = 1 if kind == Kind.HERO else 0


@njit(cache=True)
def _advance(
    entities: Records,
    projectiles: Records,
    wave: Records,
    commands: Records,
    events: Records,
    rules: Records,
    tick: int,
) -> tuple[Outcome, int]:
    """Numba needs 6 us to accept a bare record with all rules, but not one in an array."""
    return advance(entities, projectiles, wave, commands, events, rules[0], tick)


def step(state: MatchState, commands: Records) -> None:
    """Advance the match by one tick in place. Bad commands raise and leave it unchanged."""
    if state.outcome != Outcome.ONGOING:
        raise RuntimeError(f"the match is over: {state.outcome.name}")
    heroes = len(state.projectiles)
    if commands.dtype != COMMAND or commands.shape != (heroes,):
        raise ValueError(
            f"expected {heroes} COMMAND records, got {commands.shape} {commands.dtype}"
        )
    events = np.zeros(MAX_EVENTS, EVENT)
    outcome, used = _advance(
        state.entities,
        state.projectiles,
        state.wave,
        commands,
        events,
        np.frombuffer(state.rules, RULES),
        state.tick,
    )
    state.events = events[:used]
    state.tick += 1
    state.outcome = Outcome(outcome)


def state_hash(state: MatchState) -> str:
    """Fingerprint of everything that changes during a match, for replay and determinism checks."""
    digest = hashlib.blake2b(state.entities.tobytes(), digest_size=16)
    digest.update(state.projectiles.tobytes())
    digest.update(np.array([state.tick, state.outcome], "i8").tobytes())
    return digest.hexdigest()
