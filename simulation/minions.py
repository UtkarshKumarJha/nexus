"""Waves of minions: when they appear, whom they go for, and how they march."""

import math

import numpy as np
from numba import njit

from simulation.combat import gap, is_protected
from simulation.config import DT
from simulation.contracts import NEUTRAL, Kind, Records, Team
from simulation.creatures import is_creature
from simulation.lanes import lane_y
from simulation.movement import held, side

LOOK_AHEAD = 4.0  # how far in front of itself a marching minion aims for its lane
PASSED = 1.5  # a minion this far in front of its own tower is past it
MAKE_WAY = 6.0  # this far before the enemy's tower, or its ruin, a wave opens again


@njit(cache=True)
def spawn_wave(entities: Records, wave: Records, rules: np.void, tick: int) -> None:
    """Put a wave of each team into free slots. Minions that find no slot are not spawned."""
    if tick % rules["wave_interval"] != 0:
        return
    stronger = 1.0 + rules["wave_growth"] * (tick // rules["wave_interval"])
    for team in (Team.BLUE, Team.RED):
        ready = 0
        for slot in range(len(entities)):
            unit = entities[slot]
            free = unit["kind"] == Kind.MINION and unit["hp"] <= 0.0 and unit["team"] == team
            if ready == len(wave) or not free:
                continue
            entities[slot] = wave[ready]  # written for red; blue is its mirror image
            unit["team"], unit["spawned_at"] = team, tick
            if team == Team.BLUE:
                unit["x"], unit["y"] = -unit["x"], -unit["y"]
                unit["lane"], unit["lane_y"] = -unit["lane"], -unit["lane_y"]
            hp = damage = stronger
            if unit["lane_y"] == 0.0 and unit["attack_range"] < 1.0:  # the middle of the front row
                if is_open(entities, unit):
                    unit["champion"] = 1
                    hp, damage = hp * rules["champion_hp"], damage * rules["champion_damage"]
            unit["max_hp"] *= hp
            unit["hp"], unit["attack_damage"] = unit["max_hp"], unit["attack_damage"] * damage
            ready += 1


@njit(cache=True)
def is_open(entities: Records, minion: np.void) -> bool:
    """Whether the enemy's tower in the lane of this minion has fallen."""
    for unit in entities:
        if unit["kind"] == Kind.TOWER and unit["team"] != minion["team"] and unit["hp"] <= 0.0:
            if unit["y"] == minion["lane"]:
                return True
    return False


@njit(cache=True)
def minions_choose(entities: Records, rules: np.void) -> None:
    """Every minion goes for the nearest enemy unit it notices."""
    for slot in range(len(entities)):
        minion = entities[slot]
        if minion["kind"] != Kind.MINION or minion["hp"] <= 0.0:
            continue
        minion["target"], nearest = -1, rules["minion_sight"]
        for other in range(len(entities)):
            enemy = entities[other]
            if enemy["team"] in (minion["team"], NEUTRAL) or enemy["hp"] <= 0.0:
                continue
            distance = gap(minion, enemy)
            if distance < nearest and not is_protected(entities, enemy):
                minion["target"], nearest = other, distance


@njit(cache=True)
def place_beside(minion: np.void, rules: np.void) -> float:
    """How far beside the middle of its lane a minion marches.

    Waves march in formation. To pass a tower everyone steps aside by the same distance, half of
    them to each side, so a row that was straight before is straight again after it.
    """
    beside, home = minion["lane_y"], side(minion)
    ahead = rules["tower_x"] - minion["x"] * home  # negative behind its own tower
    if PASSED <= ahead <= 2.0 * rules["tower_x"] - MAKE_WAY:
        return float(beside)
    return float(beside + rules["wave_lane"] * (home if beside * home >= 0.0 else -home))


@njit(cache=True)
def minions_and_creatures_walk(entities: Records, rules: np.void, tick: int) -> None:
    """Close in on the target until it is in reach. Otherwise march along the lane, or go home.

    All steps are chosen before anyone moves. Otherwise the second of two minions that walk
    towards each other would react to where the first one has just gone.
    """
    steps = np.zeros((len(entities), 2))
    for slot in range(len(entities)):
        minion = entities[slot]
        if minion["hp"] <= 0.0 or not (minion["kind"] == Kind.MINION or is_creature(minion)):
            continue
        if held(minion, tick):
            continue
        to_x = -side(minion) * LOOK_AHEAD
        to_y = lane_y(minion["lane"], minion["x"] + to_x, rules) - minion["y"]
        to_y += place_beside(minion, rules)
        if is_creature(minion):
            to_x, to_y = minion["home_x"] - minion["x"], minion["home_y"] - minion["y"]
        if minion["target"] >= 0:
            target = entities[minion["target"]]
            if gap(minion, target) <= minion["attack_range"]:
                continue
            to_x, to_y = target["x"] - minion["x"], target["y"] - minion["y"]
        distance = math.sqrt(to_x * to_x + to_y * to_y)
        if distance > 0.0:
            step = minion["move_speed"] * DT / distance
            if is_creature(minion):
                step = min(step, 1.0)  # stop at home
            steps[slot, 0], steps[slot, 1] = to_x * step, to_y * step
    for slot in range(len(entities)):
        entities[slot]["x"] += steps[slot, 0]
        entities[slot]["y"] += steps[slot, 1]
