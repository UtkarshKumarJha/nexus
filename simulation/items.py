"""Gold, and what heroes buy with it at home.

| Item | What it does |
|---|---|
| Windsteel | Attacks hurt more |
| Quickstring | Attacks follow each other faster |
| Farsight | Attacks reach further |
| Courier Boots | Walks faster |
| Highgate Plate | Takes less damage |
| Bloodroot | More hp, and attacks heal their hero by a share of the damage |
| Splinter | Abilities do more and are ready sooner |
| Breaker | Attacks hurt towers and bases more |

A hero has room for `item_slots` of them, and one of each kind. They stay until the match ends.
"""

import numpy as np
from numba import njit

from simulation.contracts import ITEMS, EventKind, Item, Kind, Records
from simulation.events import Log, emit
from simulation.movement import at_home


@njit(cache=True)
def cost(item: int, rules: np.void) -> float:
    if item == Item.WINDSTEEL:
        return float(rules["windsteel_cost"])
    if item == Item.QUICKSTRING:
        return float(rules["quickstring_cost"])
    if item == Item.FARSIGHT:
        return float(rules["farsight_cost"])
    if item == Item.BOOTS:
        return float(rules["boots_cost"])
    if item == Item.PLATE:
        return float(rules["plate_cost"])
    if item == Item.BLOODROOT:
        return float(rules["bloodroot_cost"])
    if item == Item.SPLINTER:
        return float(rules["splinter_cost"])
    return float(rules["breaker_cost"])


@njit(cache=True)
def owns(unit: np.void, item: int) -> bool:
    return bool(unit["items"] >> item & 1)


@njit(cache=True)
def owned(unit: np.void) -> int:
    """How many items a hero has."""
    many = 0
    for item in range(ITEMS):
        many += owns(unit, item)
    return many


@njit(cache=True)
def in_shop(hero: np.void, rules: np.void) -> bool:
    """At home, or waiting there to come back to life."""
    return bool(hero["hp"] <= 0.0 or at_home(hero, rules))


@njit(cache=True)
def can_buy(hero: np.void, item: int, rules: np.void) -> bool:
    return bool(
        hero["gold"] >= cost(item, rules)
        and not owns(hero, item)
        and owned(hero) < rules["item_slots"]
        and in_shop(hero, rules)
    )


@njit(cache=True)
def buy(entities: Records, log: Log, rules: np.void, slot: int, item: int) -> None:
    """Pay for an item and put it on, if that is possible. What it does to numbers that every hero
    has is done here; the rest is asked for with `owns` where it matters."""
    hero = entities[slot]
    if not can_buy(hero, item, rules):
        return
    hero["gold"] -= cost(item, rules)
    hero["items"] |= 1 << item
    if item == Item.WINDSTEEL:
        hero["attack_damage"] += rules["windsteel_damage"]
    elif item == Item.QUICKSTRING:
        hero["attack_period"] = round(hero["attack_period"] / (1.0 + rules["quickstring_speed"]))
    elif item == Item.FARSIGHT:
        hero["attack_range"] *= 1.0 + rules["farsight_range"]
    elif item == Item.BOOTS:
        hero["move_speed"] += rules["boots_speed"]
    elif item == Item.BLOODROOT:
        hero["max_hp"] += rules["bloodroot_hp"]
        if hero["hp"] > 0.0:
            hero["hp"] += rules["bloodroot_hp"]
    emit(log, EventKind.BUY, slot, slot, float(item))


@njit(cache=True)
def power(hero: np.void, rules: np.void) -> float:
    """By how much the damage and healing of its abilities is multiplied."""
    return 1.0 + float(rules["splinter_power"]) if owns(hero, Item.SPLINTER) else 1.0


@njit(cache=True)
def haste(hero: np.void, ticks: int, rules: np.void) -> int:
    """How long a cooldown really is."""
    if owns(hero, Item.SPLINTER):
        return round(ticks * (1.0 - rules["splinter_haste"]))
    return ticks


@njit(cache=True)
def share_gold(entities: Records, log: Log, rules: np.void) -> None:
    """A death pays the hero who caused it, and its teammates close by a part of that.

    Towers and Wardens pay the whole team, wherever it is. A minion that falls to a minion or a
    tower pays nobody.
    """
    events, used = log
    for i in range(used[0]):  # what is added below are no deaths
        event = events[i]
        if event["kind"] != EventKind.DEATH or event["source"] < 0:
            continue
        killer, fallen = entities[event["source"]], entities[event["target"]]
        for_all = fallen["kind"] in (Kind.TOWER, Kind.WARDEN)
        if fallen["prize"] == 0.0 or (killer["kind"] != Kind.HERO and not for_all):
            continue
        for slot in range(len(entities)):
            hero = entities[slot]
            if hero["kind"] != Kind.HERO or hero["team"] != killer["team"]:
                continue
            share = 1.0
            if slot != event["source"] and not for_all:
                away = (hero["x"] - fallen["x"]) ** 2 + (hero["y"] - fallen["y"]) ** 2
                close = away <= rules["experience_range"] ** 2 and hero["hp"] > 0.0
                share = float(rules["gold_share"]) if close else 0.0
            if share > 0.0:
                earn(entities, log, slot, event["target"], share * fallen["prize"])


@njit(cache=True)
def earn(entities: Records, log: Log, slot: int, source: int, amount: float) -> None:
    entities[slot]["gold"] += amount
    emit(log, EventKind.GOLD, source, slot, amount)
