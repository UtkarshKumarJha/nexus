"""One tick of the game, compiled. Plain loops, so it also runs with NUMBA_DISABLE_JIT=1.

No fastmath: it would let the compiler reorder arithmetic and break reproducibility.
No cache=True: numba only watches the file a function is in, so after a change to another file it
would silently keep running with the old constants.
"""

import math

import numpy as np
from numba import njit

from simulation.abilities import cast, fly
from simulation.combat import Hits, Log, attack, emit, settle
from simulation.config import DT
from simulation.contracts import Action, EventKind, Kind, Outcome, Records, Team


@njit
def advance(
    entities: Records,
    projectiles: Records,
    commands: Records,
    events: Records,
    rules: np.void,
    tick: int,
) -> tuple[Outcome, int]:
    """Advance the match by one tick in place. Returns the outcome and the number of events."""
    check_commands(commands, len(entities))
    log = (events, np.zeros(1, np.int64))
    hits = (np.zeros(len(entities)), np.full(len(entities), -1))

    revive_and_recover(entities, len(commands), log, rules, tick)
    move_heroes(entities, commands, rules, tick)
    heroes_act(entities, projectiles, commands, hits, log, rules, tick)
    fly(entities, projectiles, hits, log, rules)
    settle(entities, hits, log, rules, tick)
    return outcome(entities), log[1][0]


@njit
def check_commands(commands: Records, units: int) -> None:
    """Refuse malformed commands before anything has changed."""
    for command in commands:
        for name in (command["move_x"], command["move_y"], command["aim_x"], command["aim_y"]):
            if not math.isfinite(name):
                raise ValueError("move and aim must be finite")
        action = command["action"]
        if action < Action.NONE or action > Action.ABILITY_2:
            raise ValueError("unknown action")
        if action == Action.ATTACK and not 0 <= command["target"] < units:
            raise ValueError("target is not an entity slot")


@njit
def revive_and_recover(entities: Records, heroes: int, log: Log, rules: np.void, tick: int) -> None:
    for slot in range(heroes):
        hero = entities[slot]
        home_x = rules["hero_spawn_x"] * (1.0 if hero["team"] == Team.RED else -1.0)
        if hero["hp"] <= 0.0:
            if tick >= hero["respawn_at"]:
                hero["x"], hero["y"] = home_x, 0.0
                hero["hp"], hero["mana"] = hero["max_hp"], hero["max_mana"]
                hero["locked_until"] = hero["dash_until"] = tick
                emit(log, EventKind.RESPAWN, -1, slot, 0.0)
            continue
        rate = 0.0
        if math.sqrt((hero["x"] - home_x) ** 2 + hero["y"] ** 2) <= rules["fountain_radius"]:
            rate = rules["fountain_rate"]
        hp = hero["hp"] + rate * hero["max_hp"] * DT
        mana = hero["mana"] + (rate * hero["max_mana"] + rules["mana_regen"]) * DT
        hero["hp"], hero["mana"] = min(hp, hero["max_hp"]), min(mana, hero["max_mana"])


@njit
def move_heroes(entities: Records, commands: Records, rules: np.void, tick: int) -> None:
    for slot in range(len(commands)):
        hero, command = entities[slot], commands[slot]
        if hero["hp"] <= 0.0:
            continue
        if tick < hero["dash_until"]:
            step_x, step_y = hero["dash_x"], hero["dash_y"]
        elif tick < hero["locked_until"]:
            continue
        else:
            length = math.sqrt(command["move_x"] ** 2 + command["move_y"] ** 2)
            distance = hero["move_speed"] * DT / max(length, 1.0)
            step_x, step_y = command["move_x"] * distance, command["move_y"] * distance
        limit_x = rules["half_length"] - hero["radius"]
        limit_y = rules["half_width"] - hero["radius"]
        hero["x"] = min(max(hero["x"] + step_x, -limit_x), limit_x)
        hero["y"] = min(max(hero["y"] + step_y, -limit_y), limit_y)


@njit
def heroes_act(
    entities: Records,
    projectiles: Records,
    commands: Records,
    hits: Hits,
    log: Log,
    rules: np.void,
    tick: int,
) -> None:
    for slot in range(len(commands)):
        command = commands[slot]
        if command["action"] == Action.ATTACK:
            if attack(entities, hits, log, slot, command["target"], tick):
                entities[slot]["locked_until"] = tick + 1 + rules["attack_lock"]
        elif command["action"] != Action.NONE:
            cast(entities, projectiles, log, rules, tick, slot, command)


@njit
def outcome(entities: Records) -> Outcome:
    blue_lost = red_lost = False
    for unit in entities:
        if unit["kind"] == Kind.BASE and unit["hp"] <= 0.0:
            if unit["team"] == Team.BLUE:
                blue_lost = True
            else:
                red_lost = True
    if blue_lost and red_lost:
        return Outcome.DRAW
    if blue_lost:
        return Outcome.RED_WIN
    if red_lost:
        return Outcome.BLUE_WIN
    return Outcome.ONGOING
