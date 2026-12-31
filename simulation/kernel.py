"""One tick of the game, compiled. Plain loops, so it also runs with NUMBA_DISABLE_JIT=1.

No fastmath: it would let the compiler reorder arithmetic and break reproducibility.
What is compiled is kept on disk, in a folder for each version of the code: see `compiled.py`.
"""

import math

import numpy as np
from numba import njit

from simulation.abilities import can_recall, cast, fly
from simulation.combat import Hits, attack, drink, settle
from simulation.config import DT
from simulation.contracts import ITEMS, Action, EventKind, Kind, Outcome, Records, Team
from simulation.creatures import creatures_fight_back, creatures_rest
from simulation.events import Log, emit
from simulation.items import buy, share_gold
from simulation.levels import share_experience
from simulation.minions import minions_and_creatures_walk, minions_choose, spawn_wave
from simulation.movement import at_home, heroes_walk, resolve, side
from simulation.passives import groves_breath
from simulation.towers import towers_choose, towers_defend
from simulation.ultimates import ultimates_work


@njit(cache=True)
def advance(
    entities: Records,
    projectiles: Records,
    wave: Records,
    commands: Records,
    events: Records,
    rules: np.void,
    tick: int,
) -> tuple[Outcome, int]:
    """Advance the match by one tick in place. Returns the outcome and the number of events."""
    check_commands(commands, len(entities))
    log = (events, np.zeros(1, np.int64))
    n = len(entities)
    hits = (np.zeros((n, 3)), np.full((n, 3), -1), np.zeros(n, np.int64), np.zeros(n, np.int64))

    revive_and_recover(entities, len(commands), log, rules, tick)
    spawn_wave(entities, wave, rules, tick)
    creatures_rest(entities, rules, tick)
    minions_choose(entities, rules)
    towers_choose(entities)

    before_x, before_y = entities["x"].copy(), entities["y"].copy()
    heroes_walk(entities, commands, tick)
    minions_and_creatures_walk(entities, rules, tick)
    resolve(entities, before_x, before_y, rules, tick)

    heroes_act(entities, projectiles, commands, hits, log, rules, tick)
    others_act(entities, hits, log, rules, tick)
    fly(entities, projectiles, hits, log, rules, tick)
    ultimates_work(entities, len(commands), hits, log, rules, tick)
    settle(entities, hits, log, rules, tick)
    drink(entities, log, rules)
    share_experience(entities, log, rules)
    share_gold(entities, log, rules)
    towers_defend(entities, log)
    creatures_fight_back(entities, log, rules, tick)
    return outcome(entities, tick + 1 >= rules["time_limit"]), log[1][0]


@njit(cache=True)
def check_commands(commands: Records, units: int) -> None:
    """Refuse malformed commands before anything has changed."""
    for command in commands:
        for name in (command["move_x"], command["move_y"], command["aim_x"], command["aim_y"]):
            if not math.isfinite(name):
                raise ValueError("move and aim must be finite")
        action = command["action"]
        if action < Action.NONE or action > Action.BUY:
            raise ValueError("unknown action")
        if action == Action.BUY and not 0 <= command["target"] < ITEMS:
            raise ValueError("target is not an item")
        if action == Action.ATTACK and not 0 <= command["target"] < units:
            raise ValueError("target is not an entity slot")


@njit(cache=True)
def revive_and_recover(entities: Records, heroes: int, log: Log, rules: np.void, tick: int) -> None:
    for slot in range(heroes):
        hero = entities[slot]
        hero["gold"] += rules["gold_per_second"] * DT
        home_x = rules["hero_spawn_x"] * side(hero)
        if hero["hp"] <= 0.0:
            if tick >= hero["respawn_at"]:
                # Beside the middle: straight ahead is the own base.
                hero["x"], hero["y"] = home_x, side(hero)
                hero["hp"], hero["mana"] = hero["max_hp"], hero["max_mana"]
                hero["locked_until"] = hero["dash_until"] = tick
                hero["stunned_until"] = hero["rooted_until"] = hero["shield_until"] = tick
                emit(log, EventKind.RESPAWN, -1, slot, 0.0)
            continue
        if 0 < hero["recall_at"] <= tick:
            hero["x"], hero["y"], hero["recall_at"] = home_x, side(hero), 0
            emit(log, EventKind.RECALL, slot, slot, 0.0)
        rate = rules["fountain_rate"] if at_home(hero, rules) else 0.0
        hp = hero["hp"] + (rate + groves_breath(entities, slot, rules)) * hero["max_hp"] * DT
        mana = hero["mana"] + (rate * hero["max_mana"] + rules["mana_regen"]) * DT
        hero["hp"], hero["mana"] = min(hp, hero["max_hp"]), min(mana, hero["max_mana"])


@njit(cache=True)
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
        if command["action"] == Action.BUY:
            buy(entities, log, rules, slot, command["target"])
            continue
        if tick < entities[slot]["stunned_until"]:
            continue
        if command["action"] == Action.ATTACK:
            if attack(entities, hits, log, rules, tick, slot, command["target"]):
                entities[slot]["locked_until"] = tick + 1 + rules["attack_lock"]
        elif command["action"] == Action.RECALL:
            stands = command["move_x"] == 0.0 and command["move_y"] == 0.0
            if stands and can_recall(entities[slot], rules, tick):
                entities[slot]["recall_at"] = tick + rules["recall_time"]
                emit(log, EventKind.CAST, slot, -1, float(command["action"]))
        elif command["action"] != Action.NONE:
            cast(entities, projectiles, hits, log, rules, tick, slot, command)


@njit(cache=True)
def others_act(entities: Records, hits: Hits, log: Log, rules: np.void, tick: int) -> None:
    for slot in range(len(entities)):
        unit = entities[slot]
        if tick < unit["stunned_until"]:
            continue
        if unit["kind"] != Kind.HERO and unit["target"] >= 0:
            attack(entities, hits, log, rules, tick, slot, unit["target"])


@njit(cache=True)
def outcome(entities: Records, time_is_up: bool) -> Outcome:
    """A fallen base decides the match. After that, time: the healthier buildings win."""
    blue_lost = red_lost = False
    blue_health = red_health = 0.0
    for unit in entities:
        if unit["kind"] == Kind.BASE and unit["hp"] <= 0.0:
            if unit["team"] == Team.BLUE:
                blue_lost = True
            else:
                red_lost = True
        if unit["kind"] in (Kind.TOWER, Kind.BASE):
            if unit["team"] == Team.BLUE:
                blue_health += unit["hp"]
            else:
                red_health += unit["hp"]
    if blue_lost and red_lost:
        return Outcome.DRAW
    if blue_lost:
        return Outcome.RED_WIN
    if red_lost:
        return Outcome.BLUE_WIN
    if not time_is_up:
        return Outcome.ONGOING
    if blue_health == red_health:
        return Outcome.DRAW
    return Outcome.BLUE_WIN if blue_health > red_health else Outcome.RED_WIN
