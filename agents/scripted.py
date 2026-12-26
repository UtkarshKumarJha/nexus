"""Hand-written bots. They are opponents and yardsticks for learned agents, not learned themselves.

Each bot reads the state and writes one hero's command. They are compiled because training asks
them for tens of thousands of decisions per second.
"""

import math
from collections.abc import Callable

import numpy as np
from numba import njit

from simulation.abilities import is_ready, missile, weakest_ally
from simulation.combat import can_attack, gap, is_building
from simulation.contracts import NEUTRAL, Action, Hero, Kind, Records
from simulation.lanes import lane_centre, lane_y, nearest_lane, river_x
from simulation.movement import side
from simulation.vision import sees

# (entities, rules, tick, slot, seed of the match, command to fill in)
type Bot = Callable[[Records, np.void, int, int, int, np.void], None]

RETREAT_BELOW, RECOVERED_ABOVE = 0.35, 0.95  # share of maximum hp
LANCE_FROM = 6.5  # throw only when the enemy is this near: beyond it, most are dodged
TOWER_MARGIN = 0.5  # how far outside a tower's reach counts as safe
WAIT_AHEAD = 3.0  # where to wait for a wave, in front of the own tower
BEHIND_WAVE = 1.5
ACTIONS = len(Action)
LANE = 2.0  # walk beside the centre line, where no building is in the way
DETOUR = 3.0  # how far beside the own base to pass it


@njit(cache=True)
def noise(seed: int, tick: int, slot: int, draw: int) -> float:
    """A random number from 0 up to 1 that depends only on its arguments.

    Bots keep no generator, so matches can run side by side in any order with the same result.
    """
    prime = 2147483647
    mixed = (seed % prime * 48271 + tick * 69621 + slot * 16807 + draw * 40692 + 1) % prime
    for _ in range(3):
        mixed = mixed * 48271 % prime
        mixed ^= mixed >> 15
    return mixed / 2147483648.0


@njit(cache=True)
def idle(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    """Stand still."""
    order(command, 0.0, 0.0, Action.NONE, -1, 0.0, 0.0)


@njit(cache=True)
def random(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    """Any direction, any action, any living enemy."""
    enemies = [
        i
        for i in range(len(entities))
        if entities[i]["team"] != entities[slot]["team"] and entities[i]["hp"] > 0.0
    ]
    target = enemies[int(noise(seed, tick, slot, 0) * len(enemies))]
    action = int(noise(seed, tick, slot, 1) * ACTIONS)
    move = noise(seed, tick, slot, 2) * 2.0 * math.pi
    aim = noise(seed, tick, slot, 3) * 2.0 * math.pi
    order(command, math.cos(move), math.sin(move), action, target, math.cos(aim), math.sin(aim))


@njit(cache=True)
def pusher(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    """Follow the wave, shoot what is in reach, stay out of tower fire, go home when hurt."""
    me = entities[slot]
    home_x = rules["hero_spawn_x"] * side(me)
    at_home = in_fountain(me, rules)
    health = me["hp"] / me["max_hp"]
    enemy = nearest_enemy_hero(entities, rules, slot)

    if health < RETREAT_BELOW or (at_home and health < RECOVERED_ABOVE):
        to_x, to_y = home_x - me["x"], -me["y"]
        chased = enemy >= 0 and gap(me, entities[enemy]) < rules["lance_range"]
        escape = (chased and not at_home) or me["hero"] == Hero.WILLOW
        order(command, to_x, to_y, Action.ABILITY_2 if escape else Action.NONE, -1, to_x, to_y)
        walk_around_base(me, rules, command)
        return

    x, y = where_to_stand(entities, rules, slot)
    to_x, to_y = x - me["x"], y - me["y"]
    if is_ready(me, Action.ABILITY_2, rules, tick) and helps_now(entities, rules, slot, enemy):
        order(command, to_x, to_y, Action.ABILITY_2, -1, 0.0, 0.0)
        walk_around_base(me, rules, command)
        return
    reach = rules["quake_radius"] if me["hero"] == Hero.BASTION else LANCE_FROM
    if (
        enemy >= 0
        and is_ready(me, Action.ABILITY_1, rules, tick)
        and gap(me, entities[enemy]) <= reach
    ):
        target = entities[enemy]
        flight = gap(me, target) / missile(me["hero"], rules)[0]
        aim_x = target["x"] + target["vx"] * flight - me["x"]
        aim_y = target["y"] + target["vy"] * flight - me["y"]
        order(command, to_x, to_y, Action.ABILITY_1, -1, aim_x, aim_y)
        walk_around_base(me, rules, command)
        return
    target_slot = best_target(entities, slot)
    action = Action.ATTACK if target_slot >= 0 else Action.NONE
    order(command, to_x, to_y, action, target_slot, 0.0, 0.0)
    walk_around_base(me, rules, command)


@njit(cache=True)
def walk_around_base(me: np.void, rules: np.void, command: np.void) -> None:
    """Heroes start behind their own base: if it is on the way, pass it on the nearer side."""
    home = side(me)
    here = me["x"] * home - rules["base_x"]
    there = here + command["move_x"] * home
    if here * there >= 0.0:
        return
    beyond = 1.0 if there > 0.0 else -1.0  # aim past it, or a bot would slow down beside it
    beside = DETOUR if me["y"] * home >= 0.0 else -DETOUR
    command["move_x"] = (beyond - here) * home
    command["move_y"] = beside * home - me["y"]


@njit(cache=True)
def walk_over_bridge(me: np.void, rules: np.void, command: np.void) -> None:
    """If the river is on the way and no lane, go along the bank to the nearest lane."""
    to_x, to_y = me["x"] + command["move_x"], me["y"] + command["move_y"]
    here, there = me["x"] - river_x(me["y"]), to_x - river_x(to_y)
    beside = me["y"] - nearest_lane(me["y"], rules)
    if here * there < 0.0 and abs(beside) > rules["bridge"] - me["radius"]:
        command["move_y"] = -beside


@njit(cache=True)
def helps_now(entities: Records, rules: np.void, slot: int, enemy: int) -> bool:
    """Whether a Bulwark or a Mend is worth its mana. Kestrel keeps its Slipstep for escapes."""
    me = entities[slot]
    if me["hero"] == Hero.WILLOW:
        ally = entities[weakest_ally(entities, rules, slot)]
        return bool(ally["max_hp"] - ally["hp"] >= rules["mend_amount"])
    near = enemy >= 0 and gap(me, entities[enemy]) <= rules["quake_radius"]
    return bool(me["hero"] == Hero.BASTION and near)


@njit(cache=True)
def hunter(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    """Chase the enemy hero wherever no tower protects it. Otherwise, play like the pusher."""
    me, enemy = entities[slot], nearest_enemy_hero(entities, rules, slot)
    healthy = me["hp"] / me["max_hp"] >= RETREAT_BELOW
    pusher(entities, rules, tick, slot, seed, command)
    recovering = command["action"] != Action.ATTACK and in_fountain(me, rules)
    if enemy < 0 or not healthy or recovering:
        return
    target = entities[enemy]
    home = side(me)
    if rules["lanes"] > 1 and abs(target["y"] - me["y"]) > rules["lane_gap"] / 2:
        return  # another lane: getting there takes longer than the chance lasts
    reach, _ = tower_limit(entities, rules, slot)
    if target["x"] * home < reach - me["attack_range"]:
        return
    distance = gap(me, target)
    x, y = target["x"] - me["x"], target["y"] - me["y"]
    if distance <= me["attack_range"] - 1.0:
        command["move_x"], command["move_y"] = 0.0, 0.0
    else:
        command["move_x"], command["move_y"] = max(target["x"] * home, reach) * home - me["x"], y
        walk_over_bridge(me, rules, command)
        walk_around_base(me, rules, command)
    if command["action"] in (Action.ABILITY_1, Action.ABILITY_2):
        return
    if can_attack(entities, slot, enemy):
        command["action"], command["target"] = Action.ATTACK, enemy
    elif me["hero"] == Hero.KESTREL and distance <= me["attack_range"] + rules["slipstep_distance"]:
        command["action"], command["aim_x"], command["aim_y"] = Action.ABILITY_2, x, y


@njit(cache=True)
def in_fountain(me: np.void, rules: np.void) -> bool:
    home_x = rules["hero_spawn_x"] * side(me)
    return bool(math.hypot(me["x"] - home_x, me["y"]) <= rules["fountain_radius"])


@njit(cache=True)
def order(
    command: np.void, x: float, y: float, action: int, target: int, aim_x: float, aim_y: float
) -> None:
    command["move_x"], command["move_y"] = x, y
    command["aim_x"], command["aim_y"] = aim_x, aim_y
    command["action"], command["target"] = action, target


@njit(cache=True)
def nearest_enemy_hero(entities: Records, rules: np.void, slot: int) -> int:
    """The nearest one that the team sees, or -1."""
    best, nearest = -1, np.inf
    for other in range(len(entities)):
        unit = entities[other]
        if unit["kind"] != Kind.HERO or unit["team"] == entities[slot]["team"] or unit["hp"] <= 0.0:
            continue
        distance = gap(entities[slot], unit)
        if distance < nearest and sees(entities, rules, entities[slot]["team"], other):
            best, nearest = other, distance
    return best


@njit(cache=True)
def best_target(entities: Records, slot: int) -> int:
    """In reach: buildings first, since they win matches, then the unit nearest to death."""
    best, lowest = -1, np.inf
    for other in range(len(entities)):
        if not can_attack(entities, slot, other):
            continue
        unit = entities[other]
        if unit["team"] == NEUTRAL:
            continue
        if unit["kind"] in (Kind.TOWER, Kind.BASE):
            return other
        if unit["hp"] < lowest:
            best, lowest = other, unit["hp"]
    return best


@njit(cache=True)
def where_to_stand(entities: Records, rules: np.void, slot: int) -> tuple[float, float]:
    """In the own lane, just behind the front of the wave, but outside a tower that would shoot."""
    me = entities[slot]
    home = side(me)
    lane = lane_centre(slot // 2, home, rules)
    front, leader = np.inf, False
    for unit in entities:
        if (
            unit["kind"] == Kind.MINION
            and unit["team"] == me["team"]
            and unit["lane"] == lane
            and unit["hp"] > 0.0
        ):
            front, leader = min(front, unit["x"] * home), True
    stand = front + BEHIND_WAVE if leader else rules["tower_x"] - WAIT_AHEAD
    limit, tower_stands = tower_limit(entities, rules, slot)
    if not tower_stands:
        stand = -rules["base_x"] + me["attack_range"]
    stand = max(stand, limit)
    return stand * home, lane_y(lane, stand, rules) + LANE * home


@njit(cache=True)
def tower_limit(entities: Records, rules: np.void, slot: int) -> tuple[float, bool]:
    """How far a hero can go in its lane before a tower or the base would shoot it, and whether a
    tower stands."""
    me = entities[slot]
    home = side(me)
    lane = lane_centre(slot // 2, home, rules)
    limit, tower_stands = -np.inf, False
    for i in range(len(entities)):
        tower = entities[i]
        if not is_building(tower) or tower["team"] == me["team"] or tower["hp"] <= 0.0:
            continue
        if tower["kind"] == Kind.TOWER:
            if tower["y"] != lane:
                continue
            tower_stands = True
        distracted = tower["target"] >= 0 and tower["target"] != slot
        if not distracted:
            reach = tower["radius"] + tower["attack_range"] + me["radius"] + TOWER_MARGIN
            limit = max(limit, tower["x"] * home + reach)
    return limit, tower_stands
