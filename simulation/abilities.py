"""What heroes can do besides attacking.

| Hero | First ability | Second ability | Ultimate |
|---|---|---|---|
| Kestrel | Lance: a projectile | Slipstep: a dash that readies Lance again | Lancefall |
| Bastion | Quake: hurts and stuns all around it | Bulwark: shields the team | Avalanche |
| Willow | Snare: a projectile that also roots | Mend: heals the ally in most need | Wildbloom |

Every hero also has Renew, which heals itself, Wellspring, which heals its team around it, and
Recall, which brings it home. What ultimates do after they were cast is in `ultimates.py`.
"""

import math

import numpy as np
from numba import njit

from simulation.combat import Hits, gap, hit
from simulation.config import DT
from simulation.contracts import Action, EventKind, Hero, Kind, Records
from simulation.events import Log, emit
from simulation.fractures import crack
from simulation.items import haste, power
from simulation.movement import at_home


@njit(cache=True)
def price(hero: int, action: int, rules: np.void) -> tuple[float, int]:
    """The mana that an ability costs, and the ticks until it is ready again."""
    if action == Action.SELF_HEAL:
        return rules["renew_mana"], rules["renew_cooldown"]
    if action == Action.AREA_HEAL:
        return rules["wellspring_mana"], rules["wellspring_cooldown"]
    if hero == Hero.BASTION:
        if action == Action.ABILITY_1:
            return rules["quake_mana"], rules["quake_cooldown"]
        if action == Action.ABILITY_2:
            return rules["bulwark_mana"], rules["bulwark_cooldown"]
        return rules["avalanche_mana"], rules["avalanche_cooldown"]
    if hero == Hero.WILLOW:
        if action == Action.ABILITY_1:
            return rules["snare_mana"], rules["snare_cooldown"]
        if action == Action.ABILITY_2:
            return rules["mend_mana"], rules["mend_cooldown"]
        return rules["wildbloom_mana"], rules["wildbloom_cooldown"]
    if action == Action.ABILITY_1:
        return rules["lance_mana"], rules["lance_cooldown"]
    if action == Action.ABILITY_2:
        return rules["slipstep_mana"], rules["slipstep_cooldown"]
    return rules["lancefall_mana"], rules["lancefall_cooldown"]


@njit(cache=True)
def missile(hero: int, rules: np.void) -> tuple[float, float, float, float]:
    """Speed, range, radius and damage of a hero's projectile. Bastion has none: its range is 0."""
    if hero == Hero.BASTION:
        return 1.0, 0.0, 0.0, 0.0
    if hero == Hero.WILLOW:
        return (
            rules["snare_speed"],
            rules["snare_range"],
            rules["snare_radius"],
            rules["snare_damage"],
        )
    return rules["lance_speed"], rules["lance_range"], rules["lance_radius"], rules["lance_damage"]


@njit(cache=True)
def ready_at(unit: np.void, action: int) -> int:
    """The tick from which an ability can be used again."""
    if action == Action.ABILITY_1:
        return int(unit["ability_1_ready"])
    if action == Action.ABILITY_2:
        return int(unit["ability_2_ready"])
    if action == Action.ULTIMATE:
        return int(unit["ultimate_ready"])
    return int(unit["self_heal_ready"] if action == Action.SELF_HEAL else unit["area_heal_ready"])


@njit(cache=True)
def is_ready(unit: np.void, action: int, rules: np.void, tick: int) -> bool:
    if action == Action.ULTIMATE and unit["level"] < rules["ultimate_level"]:
        return False
    mana, _ = price(unit["hero"], action, rules)
    return bool(tick >= ready_at(unit, action) and unit["mana"] >= mana)


@njit(cache=True)
def is_aimed(hero: int, action: int) -> bool:
    """Whether an ability needs a direction, or a place. The others work around the hero."""
    if action == Action.ABILITY_1 or action == Action.ULTIMATE:
        return hero != (Hero.BASTION if action == Action.ABILITY_1 else Hero.WILLOW)
    return bool(action == Action.ABILITY_2 and hero == Hero.KESTREL)


@njit(cache=True)
def can_recall(unit: np.void, rules: np.void, tick: int) -> bool:
    """Not while it already does, not in the air, and not where it would lead to."""
    busy = unit["recall_at"] > 0 or tick < unit["dash_until"]
    return bool(unit["hp"] > 0.0 and not busy and not at_home(unit, rules))


@njit(cache=True)
def cast(
    entities: Records,
    projectiles: Records,
    hits: Hits,
    log: Log,
    rules: np.void,
    tick: int,
    slot: int,
    command: np.void,
) -> None:
    """Use an ability if it is ready, paid for, aimed where it needs that, and of any use."""
    me, action = entities[slot], command["action"]
    hero = me["hero"]
    if me["hp"] <= 0.0 or not is_ready(me, action, rules, tick):
        return
    far = math.sqrt(command["aim_x"] ** 2 + command["aim_y"] ** 2)
    if is_aimed(hero, action) and far == 0.0:
        return
    if tick < me["rooted_until"] and leaps(hero, action):
        return
    if action in (Action.SELF_HEAL, Action.AREA_HEAL) and not heals(entities, rules, slot, action):
        return
    x, y = command["aim_x"] / max(far, 1e-300), command["aim_y"] / max(far, 1e-300)
    mana, cooldown = price(hero, action, rules)
    cooldown = haste(me, cooldown, rules)
    if action == Action.ULTIMATE and has_mastered(me, rules):
        cooldown = round(cooldown * rules["mastery_haste"])
    me["mana"] -= mana
    emit(log, EventKind.CAST, slot, -1, float(action))
    if action == Action.ABILITY_1:
        me["ability_1_ready"] = tick + cooldown
        me["locked_until"] = tick + 1 + rules["attack_lock"]
        if hero == Hero.BASTION:
            reach = me["radius"] + rules["quake_radius"]
            amount, stun = strength(me, rules["quake_damage"], rules), rules["quake_stun"]
            known = entities, hits, log, rules, tick, slot
            strike(*known, me["x"], me["y"], reach, amount, stun, 0, action)
        else:
            shot = projectiles[slot]
            shot["x"], shot["y"] = me["x"], me["y"]
            shot["aim_x"], shot["aim_y"], shot["left"] = x, y, missile(hero, rules)[1]
    elif action == Action.ABILITY_2:
        me["ability_2_ready"] = tick + cooldown
        if hero == Hero.BASTION:
            raise_shields(entities, rules, tick, slot)
        elif hero == Hero.WILLOW:
            best = weakest_ally(entities, rules, slot)
            heal(entities, log, slot, best, strength(me, rules["mend_amount"], rules))
        else:
            dash(me, x, y, rules["slipstep_distance"], rules["slipstep_time"], tick)
            # A hero has only one Lance in the air: the next one waits until the last has landed.
            flight = projectiles[slot]["left"] / (rules["lance_speed"] * DT)
            me["ability_1_ready"] = tick + math.ceil(flight)
    elif action == Action.ULTIMATE:
        me["ultimate_ready"] = tick + cooldown
        begin_ultimate(me, x, y, far, rules, tick)
    elif action == Action.SELF_HEAL:
        me["self_heal_ready"] = tick + cooldown
        heal(entities, log, slot, slot, rules["renew_share"] * me["max_hp"])
    else:
        me["area_heal_ready"] = tick + cooldown
        for other in range(len(entities)):
            if is_friend(entities, slot, other, me["x"], me["y"], rules["wellspring_radius"]):
                share = rules["wellspring_share"] * entities[other]["max_hp"]
                heal(entities, log, slot, other, share)


@njit(cache=True)
def leaps(hero: int, action: int) -> bool:
    """Whether the hero leaves its place with this ability, which roots prevent."""
    if hero == Hero.KESTREL:
        return bool(action == Action.ABILITY_2)
    return bool(hero == Hero.BASTION and action == Action.ULTIMATE)


@njit(cache=True)
def dash(me: np.void, x: float, y: float, distance: float, ticks: int, tick: int) -> None:
    me["dash_until"] = tick + 1 + ticks
    me["dash_x"], me["dash_y"] = x * (distance / ticks), y * (distance / ticks)


@njit(cache=True)
def begin_ultimate(me: np.void, x: float, y: float, far: float, rules: np.void, tick: int) -> None:
    """Note where it works and until when. The rest happens in `ultimates.py`."""
    if me["hero"] == Hero.BASTION:
        far, ticks = min(far, rules["avalanche_range"]), rules["avalanche_time"]
        dash(me, x, y, far, ticks, tick)
    elif me["hero"] == Hero.WILLOW:
        far, ticks = 0.0, rules["wildbloom_time"]
    else:
        far, ticks = min(far, rules["lancefall_range"]), rules["lancefall_time"]
    me["ultimate_x"], me["ultimate_y"] = me["x"] + x * far, me["y"] + y * far
    me["ultimate_until"] = tick + ticks
    if me["hero"] != Hero.BASTION:
        me["locked_until"] = tick + 1 + rules["attack_lock"]


@njit(cache=True)
def touches(unit: np.void, x: float, y: float, radius: float) -> bool:
    """Whether a body reaches into a circle on the ground."""
    reach = radius + unit["radius"]
    return bool((unit["x"] - x) ** 2 + (unit["y"] - y) ** 2 <= reach**2)


@njit(cache=True)
def strike(
    entities: Records,
    hits: Hits,
    log: Log,
    rules: np.void,
    tick: int,
    slot: int,
    x: float,
    y: float,
    radius: float,
    amount: float,
    stun: int,
    root: int,
    action: int,
) -> None:
    """Hurt every enemy in a circle, and hold it for so many ticks."""
    for other in range(len(entities)):
        if can_be_struck(entities, slot, other) and touches(entities[other], x, y, radius):
            hit(entities, hits, log, rules, tick, slot, other, amount, action)
            crack(entities, rules, tick, slot, other)
            hits[2][other] = max(hits[2][other], stun)
            hits[3][other] = max(hits[3][other], root)


@njit(cache=True)
def is_friend(entities: Records, slot: int, other: int, x: float, y: float, radius: float) -> bool:
    """A living hero or minion of the own team in a circle. May be the hero itself."""
    unit = entities[other]
    return bool(
        unit["hp"] > 0.0
        and unit["team"] == entities[slot]["team"]
        and unit["kind"] in (Kind.HERO, Kind.MINION)
        and touches(unit, x, y, radius)
    )


@njit(cache=True)
def raise_shields(entities: Records, rules: np.void, tick: int, slot: int) -> None:
    """Shield a hero, and with a share of that every teammate close by."""
    me = entities[slot]
    full = strength(me, rules["bulwark_shield"], rules)
    for other in range(len(entities)):
        unit, near = entities[other], rules["bulwark_reach"]
        if unit["kind"] != Kind.HERO or not is_friend(
            entities, slot, other, me["x"], me["y"], near
        ):
            continue
        amount = full if other == slot else rules["bulwark_share"] * full
        if tick >= unit["shield_until"] or unit["shield"] < amount:
            unit["shield"], unit["shield_by"] = amount, slot
            unit["shield_until"] = tick + 1 + rules["bulwark_time"]


@njit(cache=True)
def heal(entities: Records, log: Log, slot: int, other: int, amount: float) -> None:
    unit = entities[other]
    hp = min(unit["hp"] + amount, unit["max_hp"])
    if hp > unit["hp"]:
        emit(log, EventKind.HEAL, slot, other, hp - unit["hp"])
        unit["hp"] = hp


@njit(cache=True)
def heals(entities: Records, rules: np.void, slot: int, action: int) -> bool:
    """Whether Renew or Wellspring would heal anybody. If not, it stays ready."""
    me = entities[slot]
    if action == Action.SELF_HEAL:
        return bool(me["hp"] < me["max_hp"])
    for other in range(len(entities)):
        hurt = entities[other]["hp"] < entities[other]["max_hp"]
        if hurt and is_friend(entities, slot, other, me["x"], me["y"], rules["wellspring_radius"]):
            return True
    return False


@njit(cache=True)
def weakest_ally(entities: Records, rules: np.void, slot: int) -> int:
    """May be the hero itself."""
    me, best, lowest = entities[slot], slot, np.inf
    for other in range(len(entities)):
        unit = entities[other]
        if unit["kind"] != Kind.HERO or unit["team"] != me["team"] or unit["hp"] <= 0.0:
            continue
        share = unit["hp"] / unit["max_hp"]
        if share < lowest and gap(me, unit) <= rules["mend_range"]:
            best, lowest = other, share
    return best


@njit(cache=True)
def strength(me: np.void, amount: float, rules: np.void) -> float:
    """The damage or healing of an ability, with what levels and items add to it."""
    return float((amount + (me["level"] - 1) * rules["ability_per_level"]) * power(me, rules))


@njit(cache=True)
def has_mastered(me: np.void, rules: np.void) -> bool:
    """Whether its ultimate has reached its full strength."""
    return bool(me["level"] >= rules["mastery_level"])


@njit(cache=True)
def ultimate_strength(me: np.void, amount: float, rules: np.void) -> float:
    more = float(rules["mastery_power"]) if has_mastered(me, rules) else 0.0
    return strength(me, amount, rules) * (1.0 + more)


@njit(cache=True)
def can_be_struck(entities: Records, slot: int, other: int) -> bool:
    """Abilities strike living enemies and creatures, never buildings."""
    unit = entities[other]
    return bool(
        unit["hp"] > 0.0
        and unit["team"] != entities[slot]["team"]
        and unit["kind"] not in (Kind.TOWER, Kind.BASE)
    )


@njit(cache=True)
def fly(
    entities: Records, projectiles: Records, hits: Hits, log: Log, rules: np.void, tick: int
) -> None:
    """Move every projectile and stop it at the first enemy on its path."""
    for owner in range(len(projectiles)):
        shot = projectiles[owner]
        if shot["left"] <= 0.0:
            continue
        kind = entities[owner]["hero"]
        speed, _, radius, damage = missile(kind, rules)
        step = min(speed * DT, shot["left"])
        struck, nearest = -1, step
        for slot in range(len(entities)):
            if not can_be_struck(entities, owner, slot):
                continue
            unit = entities[slot]
            to_x, to_y = unit["x"] - shot["x"], unit["y"] - shot["y"]
            along = min(max(to_x * shot["aim_x"] + to_y * shot["aim_y"], 0.0), step)
            miss_x, miss_y = to_x - along * shot["aim_x"], to_y - along * shot["aim_y"]
            touch = unit["radius"] + radius
            if miss_x**2 + miss_y**2 <= touch**2 and (struck < 0 or along < nearest):
                struck, nearest = slot, along
        shot["x"] += shot["aim_x"] * nearest
        shot["y"] += shot["aim_y"] * nearest
        shot["left"] -= step
        if struck >= 0:
            shot["left"] = 0.0
            amount = strength(entities[owner], damage, rules)
            hit(entities, hits, log, rules, tick, owner, struck, amount, Action.ABILITY_1)
            crack(entities, rules, tick, owner, struck)
            if kind == Hero.WILLOW:
                hits[3][struck] = max(hits[3][struck], rules["snare_root"])
