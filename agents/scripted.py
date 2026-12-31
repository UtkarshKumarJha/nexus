"""Hand-written bots. They are opponents and yardsticks for learned agents, not learned themselves.

Each bot reads the state and writes one hero's command. They are compiled because training asks
them for tens of thousands of decisions per second.
"""

import math
from collections.abc import Callable

import numpy as np
from numba import njit

from simulation.abilities import is_friend, is_ready, missile, touches, weakest_ally
from simulation.combat import can_attack, gap, is_building
from simulation.config import DT
from simulation.contracts import ITEMS, NEUTRAL, Action, Hero, Item, Kind, Records
from simulation.items import can_buy, owns
from simulation.lanes import lane_centre, lane_y, nearest_lane, river_x
from simulation.movement import at_home, side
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
HEAL_BELOW = 0.6  # share of maximum hp
WOUNDED = 3  # so many friends have to need a Wellspring
SAVES = 1.3  # recall only if the way home on foot takes so many times as long
CALM = 4.0  # recall only if every enemy is this much further away than it can strike
FAR_SHOT = 3.0  # whoever strikes further than this fights from a distance
STAND_OFF = 1.5  # an enemy hero this much closer than it has to be is too close
CAUGHT = 2.0  # as near as this, steps are not enough to get away
# What each hero buys, in this order.
WISHES = (
    (Item.BOOTS, Item.WINDSTEEL, Item.QUICKSTRING, Item.BREAKER),
    (Item.BOOTS, Item.PLATE, Item.BLOODROOT, Item.WINDSTEEL),
    (Item.BOOTS, Item.SPLINTER, Item.FARSIGHT, Item.PLATE),
)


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
def quirk(seed: int, slot: int, draw: int) -> float:
    """What makes this hero play a little differently from others, from -1 to 1, all match long.

    Without it, both teams would do the same at the same time on this symmetrical map. With seed 0
    nobody has quirks, so tests can compare the sides.
    """
    return 2.0 * noise(seed, 0, slot, 10 + draw) - 1.0 if seed else 0.0


@njit(cache=True)
def lane_of(rules: np.void, slot: int, seed: int) -> int:
    """Heroes share out the lanes in order, but a team may begin with another lane."""
    first = int(noise(seed, 0, slot % 2, 9) * rules["lanes"]) if seed else 0
    return int((slot // 2 + first) % rules["lanes"])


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
    if action == Action.BUY:
        target %= ITEMS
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
    push(entities, rules, tick, slot, seed, command)
    walk_around_base(entities[slot], rules, command)
    leave_lancefall(entities, rules, tick, slot, command)
    shop(entities[slot], rules, command)


@njit(cache=True)
def shop(me: np.void, rules: np.void, command: np.void) -> None:
    """Buy the next item of the list as soon as there is gold for it."""
    for item in WISHES[me["hero"]]:
        if not owns(me, item):
            if can_buy(me, item, rules):
                command["action"], command["target"] = Action.BUY, item
            return


@njit(cache=True)
def push(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    me = entities[slot]
    home_x = rules["hero_spawn_x"] * side(me)
    home = at_home(me, rules)
    health = me["hp"] / me["max_hp"]
    enemy = nearest_enemy_hero(entities, rules, slot)
    if me["recall_at"] > 0:
        order(command, 0.0, 0.0, Action.NONE, -1, 0.0, 0.0)
        return
    if health < retreats_below(seed, slot) or (home and health < RECOVERED_ABOVE):
        to_x, to_y = home_x - me["x"], -me["y"]
        far = math.hypot(to_x, to_y) > SAVES * rules["recall_time"] * DT * me["move_speed"]
        if not home and is_ready(me, Action.SELF_HEAL, rules, tick):
            order(command, to_x, to_y, Action.SELF_HEAL, -1, 0.0, 0.0)
            return
        if far and is_calm(entities, rules, slot):
            order(command, 0.0, 0.0, Action.RECALL, -1, 0.0, 0.0)
            return
        chased = enemy >= 0 and gap(me, entities[enemy]) < rules["lance_range"]
        escape = (chased and not home) or me["hero"] == Hero.WILLOW
        order(command, to_x, to_y, Action.ABILITY_2 if escape else Action.NONE, -1, to_x, to_y)
        return

    x, y = where_to_stand(entities, rules, slot, seed)
    to_x, to_y = x - me["x"], y - me["y"]
    for action in (Action.ULTIMATE, Action.ABILITY_2, Action.SELF_HEAL, Action.AREA_HEAL):
        if is_ready(me, action, rules, tick) and helps_now(
            entities, rules, slot, enemy, action, seed
        ):
            aim_x = entities[enemy]["x"] - me["x"] if enemy >= 0 else 0.0
            aim_y = entities[enemy]["y"] - me["y"] if enemy >= 0 else 0.0
            order(command, to_x, to_y, action, -1, aim_x, aim_y)
            return
    reach = LANCE_FROM + quirk(seed, slot, 2)
    if me["hero"] == Hero.BASTION:
        reach = rules["quake_radius"]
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
        return
    target_slot = best_target(entities, slot)
    action = Action.ATTACK if target_slot >= 0 else Action.NONE
    order(command, to_x, to_y, action, target_slot, 0.0, 0.0)


@njit(cache=True)
def retreats_below(seed: int, slot: int) -> float:
    return RETREAT_BELOW + 0.1 * quirk(seed, slot, 0)


@njit(cache=True)
def leave_lancefall(
    entities: Records, rules: np.void, tick: int, slot: int, command: np.void
) -> None:
    """Walk straight out of a rain of lances, whatever else is on the mind."""
    me = entities[slot]
    for enemy in entities:
        if (
            enemy["kind"] == Kind.HERO
            and enemy["hero"] == Hero.KESTREL
            and enemy["team"] != me["team"]
            and enemy["ultimate_until"] > tick
            and touches(me, enemy["ultimate_x"], enemy["ultimate_y"], rules["lancefall_radius"])
        ):
            x, y = me["x"] - enemy["ultimate_x"], me["y"] - enemy["ultimate_y"]
            if x == 0.0 and y == 0.0:
                x = side(me)
            away = 1.0 / math.sqrt(x * x + y * y)
            command["move_x"], command["move_y"] = x * away, y * away
            if command["action"] == Action.RECALL:  # which walking would break
                command["action"] = Action.NONE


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
def helps_now(
    entities: Records, rules: np.void, slot: int, enemy: int, action: int, seed: int
) -> bool:
    """Whether an ability is worth its mana. Kestrel keeps its Slipstep for escapes."""
    me = entities[slot]
    if action == Action.SELF_HEAL:
        return bool(me["hp"] < (HEAL_BELOW + 0.15 * quirk(seed, slot, 1)) * me["max_hp"])
    if action == Action.AREA_HEAL:
        wounded = 0
        for other in range(len(entities)):
            missing = entities[other]["max_hp"] - entities[other]["hp"]
            if missing >= rules["wellspring_share"] * entities[other]["max_hp"]:
                reach = rules["wellspring_radius"]
                wounded += is_friend(entities, slot, other, me["x"], me["y"], reach)
        return wounded >= WOUNDED
    away = gap(me, entities[enemy]) if enemy >= 0 else np.inf
    if action == Action.ULTIMATE:
        if me["hero"] == Hero.KESTREL:
            return bool(away <= LANCE_FROM + quirk(seed, slot, 2))
        if me["hero"] == Hero.WILLOW:
            return bool(away + me["radius"] <= rules["wildbloom_radius"])
        limit, _ = tower_limit(entities, rules, slot, seed)  # do not leap below a tower
        return bool(
            rules["quake_radius"] < away <= rules["avalanche_range"]
            and entities[enemy]["x"] * side(me) >= limit
        )
    if me["hero"] == Hero.WILLOW:
        ally = entities[weakest_ally(entities, rules, slot)]
        return bool(ally["max_hp"] - ally["hp"] >= rules["mend_amount"])
    return bool(me["hero"] == Hero.BASTION and away <= rules["quake_radius"])


@njit(cache=True)
def is_calm(entities: Records, rules: np.void, slot: int) -> bool:
    """Whether nobody seen can soon strike this hero, so that a Recall may succeed."""
    me = entities[slot]
    for other in range(len(entities)):
        unit = entities[other]
        if (
            unit["hp"] > 0.0
            and unit["team"] == 1 - me["team"]
            and gap(me, unit) <= unit["attack_range"] + CALM
            and sees(entities, rules, me["team"], other)
        ):
            return False
    return True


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
    healthy = me["hp"] / me["max_hp"] >= retreats_below(seed, slot)
    pusher(entities, rules, tick, slot, seed, command)
    recovering = command["action"] != Action.ATTACK and at_home(me, rules)
    if enemy < 0 or not healthy or recovering or me["recall_at"] > 0:
        return
    target = entities[enemy]
    home = side(me)
    if rules["lanes"] > 1 and abs(target["y"] - me["y"]) > rules["lane_gap"] / 2:
        return  # another lane: getting there takes longer than the chance lasts
    reach, _ = tower_limit(entities, rules, slot, seed)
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
    leave_lancefall(entities, rules, tick, slot, command)
    if command["action"] > Action.ATTACK:
        return
    if can_attack(entities, slot, enemy):
        command["action"], command["target"] = Action.ATTACK, enemy
    elif me["hero"] == Hero.KESTREL and distance <= me["attack_range"] + rules["slipstep_distance"]:
        command["action"], command["aim_x"], command["aim_y"] = Action.ABILITY_2, x, y


@njit(cache=True)
def archer(
    entities: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seed: int,
    command: np.void,
) -> None:
    """Hunt from a distance: shoot, step back from who comes near, and dash only to get away.

    Heroes who strike from near fight like the hunter, which stays as it is: every agent so far was
    measured against it.
    """
    hunter(entities, rules, tick, slot, seed, command)
    me, enemy = entities[slot], nearest_enemy_hero(entities, rules, slot)
    healthy = me["hp"] / me["max_hp"] >= retreats_below(seed, slot)
    if me["attack_range"] < FAR_SHOT or enemy < 0 or not healthy or me["recall_at"] > 0:
        return
    target = entities[enemy]
    distance = gap(me, target)
    kestrel = me["hero"] == Hero.KESTREL
    if kestrel and command["action"] == Action.ABILITY_2:
        near = best_target(entities, slot)
        command["action"], command["target"] = Action.ATTACK if near >= 0 else Action.NONE, near
    if distance >= me["attack_range"] - STAND_OFF:
        return
    x, y, home = me["x"] - target["x"], me["y"] - target["y"], side(me)
    away = max(math.hypot(x, y), 1e-6)
    x, y = x / away + 0.5 * home, y / away  # rather towards home than into a corner
    if kestrel and distance < CAUGHT and is_ready(me, Action.ABILITY_2, rules, tick):
        command["action"], command["aim_x"], command["aim_y"] = Action.ABILITY_2, x, y
    limit, _ = tower_limit(entities, rules, slot, seed)
    command["move_x"] = max((me["x"] + 3.0 * x) * home, limit) * home - me["x"]
    command["move_y"] = 3.0 * y
    walk_over_bridge(me, rules, command)
    leave_lancefall(entities, rules, tick, slot, command)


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
def where_to_stand(entities: Records, rules: np.void, slot: int, seed: int) -> tuple[float, float]:
    """In the own lane, just behind the front of the wave, but outside a tower that would shoot."""
    me = entities[slot]
    home = side(me)
    lane = lane_centre(lane_of(rules, slot, seed), home, rules)
    front, leader = np.inf, False
    for unit in entities:
        if (
            unit["kind"] == Kind.MINION
            and unit["team"] == me["team"]
            and unit["lane"] == lane
            and unit["hp"] > 0.0
        ):
            front, leader = min(front, unit["x"] * home), True
    behind = BEHIND_WAVE + 0.75 * quirk(seed, slot, 3)
    stand = front + behind if leader else rules["tower_x"] - WAIT_AHEAD
    limit, tower_stands = tower_limit(entities, rules, slot, seed)
    if not tower_stands:
        stand = -rules["base_x"] + me["attack_range"]
    stand = max(stand, limit)
    beside = LANE + abs(quirk(seed, slot, 4))
    return stand * home, lane_y(lane, stand, rules) + beside * home


@njit(cache=True)
def tower_limit(entities: Records, rules: np.void, slot: int, seed: int) -> tuple[float, bool]:
    """How far a hero can go in its lane before a tower or the base would shoot it, and whether a
    tower stands."""
    me = entities[slot]
    home = side(me)
    lane = lane_centre(lane_of(rules, slot, seed), home, rules)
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
