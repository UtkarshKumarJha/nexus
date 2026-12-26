"""What heroes can do besides attacking.

| Hero | First ability | Second ability |
|---|---|---|
| Kestrel | Lance: a projectile | Slipstep: a dash that also makes Lance ready again |
| Bastion | Quake: hurts and stuns all enemies around it | Bulwark: a shield for a while |
| Willow | Snare: a slower projectile that also roots | Mend: heals the ally in most need |
"""

import math

import numpy as np
from numba import njit

from simulation.combat import Hits, Log, emit, gap, hit
from simulation.config import DT
from simulation.contracts import Action, EventKind, Hero, Kind, Records


@njit(cache=True)
def price(hero: int, action: int, rules: np.void) -> tuple[float, int]:
    """The mana that an ability costs, and the ticks until it is ready again."""
    first = action == Action.ABILITY_1
    if hero == Hero.BASTION:
        if first:
            return rules["quake_mana"], rules["quake_cooldown"]
        return rules["bulwark_mana"], rules["bulwark_cooldown"]
    if hero == Hero.WILLOW:
        if first:
            return rules["snare_mana"], rules["snare_cooldown"]
        return rules["mend_mana"], rules["mend_cooldown"]
    if first:
        return rules["lance_mana"], rules["lance_cooldown"]
    return rules["slipstep_mana"], rules["slipstep_cooldown"]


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
def is_ready(unit: np.void, action: int, rules: np.void, tick: int) -> bool:
    mana, _ = price(unit["hero"], action, rules)
    ready = unit["ability_1_ready"] if action == Action.ABILITY_1 else unit["ability_2_ready"]
    return bool(tick >= ready and unit["mana"] >= mana)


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
    """Use an ability if it is ready, paid for, and aimed where it needs a direction."""
    me, action = entities[slot], command["action"]
    kind, first = me["hero"], action == Action.ABILITY_1
    if me["hp"] <= 0.0 or not is_ready(me, action, rules, tick):
        return
    aim = math.sqrt(command["aim_x"] ** 2 + command["aim_y"] ** 2)
    if aim == 0.0 and (kind == Hero.KESTREL or (kind == Hero.WILLOW and first)):
        return
    x, y = command["aim_x"] / max(aim, 1e-300), command["aim_y"] / max(aim, 1e-300)
    if kind == Hero.KESTREL and not first and tick < me["rooted_until"]:
        return
    mana, cooldown = price(kind, action, rules)
    me["mana"] -= mana
    emit(log, EventKind.CAST, slot, -1, float(action))
    if first:
        me["ability_1_ready"] = tick + cooldown
        me["locked_until"] = tick + 1 + rules["attack_lock"]
        if kind == Hero.BASTION:
            quake(entities, hits, log, rules, tick, slot)
        else:
            shot = projectiles[slot]
            shot["x"], shot["y"] = me["x"], me["y"]
            shot["aim_x"], shot["aim_y"], shot["left"] = x, y, missile(kind, rules)[1]
        return
    me["ability_2_ready"] = tick + cooldown
    if kind == Hero.BASTION:
        me["shield"], me["shield_until"] = rules["bulwark_shield"], tick + 1 + rules["bulwark_time"]
    elif kind == Hero.WILLOW:
        mend(entities, log, rules, slot)
    else:
        me["dash_until"] = tick + 1 + rules["slipstep_time"]
        step = rules["slipstep_distance"] / rules["slipstep_time"]
        me["dash_x"], me["dash_y"] = x * step, y * step
        # A hero has only one Lance in the air, so the next one waits until the last has landed.
        flight = projectiles[slot]["left"] / (rules["lance_speed"] * DT)
        me["ability_1_ready"] = tick + math.ceil(flight)


@njit(cache=True)
def quake(entities: Records, hits: Hits, log: Log, rules: np.void, tick: int, slot: int) -> None:
    for other in range(len(entities)):
        if can_be_struck(entities, slot, other) and (
            gap(entities[slot], entities[other]) <= rules["quake_radius"]
        ):
            amount = rules["quake_damage"] + growth(entities[slot], rules)
            hit(entities, hits, log, rules, tick, slot, other, amount)
            hits[2][other] = max(hits[2][other], rules["quake_stun"])


@njit(cache=True)
def mend(entities: Records, log: Log, rules: np.void, slot: int) -> None:
    """Heal whoever has the smallest share of hp left among the near heroes of the own team."""
    best = weakest_ally(entities, rules, slot)
    amount = rules["mend_amount"] + growth(entities[slot], rules)
    ally = entities[best]
    ally["hp"] = min(ally["hp"] + amount, ally["max_hp"])
    emit(log, EventKind.HEAL, slot, best, amount)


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
def growth(me: np.void, rules: np.void) -> float:
    """What levels add to an ability."""
    return float((me["level"] - 1) * rules["ability_per_level"])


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
            amount = damage + growth(entities[owner], rules)
            hit(entities, hits, log, rules, tick, owner, struck, amount)
            if kind == Hero.WILLOW:
                hits[3][struck] = max(hits[3][struck], rules["snare_root"])
