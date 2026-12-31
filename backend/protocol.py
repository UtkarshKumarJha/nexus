"""The messages that a client receives, as plain data for JSON. Change them, change PROTOCOL."""

from dataclasses import asdict
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

from simulation import Action, EventKind, Kind, MatchConfig, MatchState
from simulation.abilities import missile, price
from simulation.combat import siege
from simulation.config import DT, TICKS_PER_SECOND
from simulation.contracts import Hero, Item, Records
from simulation.items import cost, owns
from simulation.lanes import BEND, lane_y, river_x
from simulation.match import lane_centres
from simulation.vision import sees, sees_place, sight
from training.telemetry import STATS

PROTOCOL = 14
RIVER_SHOWN = 70  # how far the river is described, to both sides of the middle

ABILITIES = {
    Hero.KESTREL: ("Lance", "Slipstep", "Lancefall", "Renew", "Wellspring", "Recall"),
    Hero.BASTION: ("Quake", "Bulwark", "Avalanche", "Renew", "Wellspring", "Recall"),
    Hero.WILLOW: ("Snare", "Mend", "Wildbloom", "Renew", "Wellspring", "Recall"),
}  # in the order of Action, from ABILITY_1 on
# Names and effects for people. Prices and numbers come from the rules.
ITEMS = {
    Item.WINDSTEEL: ("Windsteel", "+{windsteel_damage:.0f} attack damage"),
    Item.QUICKSTRING: ("Quickstring", "attacks {quickstring_speed:.0%} faster"),
    Item.FARSIGHT: ("Farsight", "attacks reach {farsight_range:.0%} further"),
    Item.BOOTS: ("Courier Boots", "+{boots_speed:g} walking speed"),
    Item.PLATE: ("Highgate Plate", "takes {plate_cut:.0%} less damage"),
    Item.BLOODROOT: (
        "Bloodroot",
        "+{bloodroot_hp:.0f} hp, heals by {bloodroot_drink:.0%} of its damage",
    ),
    Item.SPLINTER: (
        "Nexus Splinter",
        "abilities {splinter_power:.0%} stronger, {splinter_haste:.0%} sooner",
    ),
    Item.BREAKER: ("Breaker", "{breaker_bonus:.0%} more damage to buildings"),
}
WAITS = (
    *("ability_1_ready", "ability_2_ready", "ultimate_ready"),
    *("self_heal_ready", "area_heal_ready"),
)

SHOWN_STATS = ("hero_damage", "building_damage", "healing")

# What a snapshot tells about units, by its name in the simulation.
SHOWN = (
    *("x", "y", "hp", "max_hp", "mana", "max_mana", "radius", "attack_range", "kind", "team"),
    *("hero", "level", "kills", "deaths", "spawned_at", "strong_until", "shield", "shield_until"),
    *("stunned_until", "rooted_until", "respawn_at", "recall_at", *WAITS),
    *("ultimate_until", "ultimate_x", "ultimate_y", "gold", "items", "cracked_until", "champion"),
)
HERO = int(Kind.HERO)
KIND_NAMES = [kind.name.lower() for kind in Kind]
HERO_NAMES = [hero.name.lower() for hero in Hero]
EVENT_NAMES = [kind.name.lower() for kind in EventKind]

type Message = dict[str, Any]


class Shown(Protocol):
    """A match that clients can watch: played live, or from a recording."""

    names: tuple[str, ...]
    seed: int
    match: MatchState
    commands: Records  # what each hero was told to do in the newest tick

    def tick(self) -> None: ...


def welcome(live: Shown) -> Message:
    """Sent first, and again whenever a new match starts: everything that does not change."""
    config = live.match.config
    return {
        "type": "welcome",
        "protocol": PROTOCOL,
        "tick_seconds": DT,
        "names": list(live.names),  # by hero: the hero in slot i has the id i
        "seed": live.seed,
        "time_limit": config.time_limit,
        "recall_time": config.recall_time,
        "ultimate_level": config.ultimate_level,
        "mastery_level": config.mastery_level,
        "item_slots": config.item_slots,
        "shop": [
            {
                "item": item.name.lower(),
                "name": name,
                "cost": cost(item, live.match.rules),
                "effect": effect.format_map(asdict(config)),
            }
            for item, (name, effect) in ITEMS.items()
        ],
        "mana": {  # that each ability costs, in the order of a hero's `abilities`
            hero.name.lower(): [
                price(hero, Action.ABILITY_1 + i, live.match.rules)[0] for i in range(len(WAITS))
            ]
            for hero in Hero
        },
        "aims": _aims(config),
        "ultimates": {  # how wide and how long: for Bastion the blow, and the time in the air
            "kestrel": {"radius": config.lancefall_radius, "time": config.lancefall_time},
            "bastion": {"radius": config.avalanche_radius, "time": config.avalanche_time},
            "willow": {"radius": config.wildbloom_radius, "time": config.wildbloom_time},
        },
        "map": {
            "half_length": config.half_length,
            "half_width": config.half_width,
            "fog": bool(config.fog),
            "lanes": [
                [[x, lane_y(centre, x, live.match.rules)] for x in _turns(config)]
                for centre in lane_centres(config)
            ],
            "river": {
                "half_width": config.river,
                "bridge": config.bridge,
                # Every whole y, and on beyond the edge of the map, where only the eye goes.
                "x": [round(river_x(float(y)), 3) for y in range(-RIVER_SHOWN, RIVER_SHOWN + 1)],
            },
            "fountain_x": config.hero_spawn_x,
            "fountain_radius": config.fountain_radius,
        },
    }


def _aims(config: MatchConfig) -> Message:
    """How far each ability of a hero goes and how wide it is, in the order of its `abilities`.

    `reach` is 0 for what works around the hero. A body is hit if it touches the circle or the line.
    """

    def aim(shape: str, reach: float, radius: float) -> Message:
        return {"shape": shape, "reach": reach, "radius": radius}

    heals = None, aim("circle", 0.0, config.wellspring_radius)
    kestrel, bastion, willow = (config.stats_of(hero.name.lower()).radius for hero in Hero)
    return {
        "kestrel": [
            aim("line", config.lance_range, config.lance_radius),
            aim("line", config.slipstep_distance, kestrel),
            aim("circle", config.lancefall_range, config.lancefall_radius),
            *heals,
        ],
        "bastion": [
            aim("circle", 0.0, bastion + config.quake_radius),
            aim("circle", 0.0, config.bulwark_reach),
            aim("circle", config.avalanche_range, bastion + config.avalanche_radius),
            *heals,
        ],
        "willow": [
            aim("line", config.snare_range, config.snare_radius),
            aim("circle", 0.0, willow + config.mend_range),
            aim("circle", 0.0, config.wildbloom_radius),
            *heals,
        ],
    }


def _turns(config: MatchConfig) -> list[float]:
    """The x of every point where a lane may change its direction, from blue to red."""
    bend = config.tower_x + BEND
    return [-config.base_x, -bend, bend, config.base_x]


def snapshot(live: Shown, team: int | None = None) -> Message:
    """Sent after a tick: living units, dead heroes, and what just happened.

    For a player it leaves out what their team does not see. Without a team, it holds everything.
    """
    match = live.match
    entities, rules = match.entities, match.rules
    # Plain numbers, one list for each field: reading a record field by field is ten times slower.
    column = {name: entities[name].tolist() for name in SHOWN}
    kinds, hps, teams = column["kind"], column["hp"], column["team"]
    ids = [born * len(kinds) + slot for slot, born in enumerate(column["spawned_at"])]
    eyes: dict[int, float] = {}  # how far each kind of unit sees

    def seen(slot: int) -> bool:
        return team is None or slot < 0 or bool(sees(entities, rules, team, slot))

    def seconds(name: str, slot: int) -> float:
        return round(max(column[name][slot] - match.tick, 0) * DT, 2)

    units, hidden = [], []
    for slot, kind in enumerate(kinds):
        alive, is_hero = hps[slot] > 0.0, kind == HERO
        if not alive and not is_hero:
            continue
        if alive and not seen(slot):
            if is_hero:
                score: Message = {"hero": HERO_NAMES[column["hero"][slot]]}
                score |= {name: column[name][slot] for name in ("team", "level", "kills", "deaths")}
                hidden.append({"id": ids[slot]} | score)
            continue
        if kind not in eyes:
            eyes[kind] = sight(entities[slot], rules)
        shown: Message = {
            "id": ids[slot],
            "kind": KIND_NAMES[kind],
            "team": teams[slot],
            "x": round(column["x"][slot], 3),
            "y": round(column["y"][slot], 3),
            "hp": round(hps[slot], 1),
            "max_hp": column["max_hp"][slot],
            "radius": column["radius"][slot],
            "reach": column["attack_range"][slot],
            "sight": eyes[kind],
        }
        if is_hero:
            hero = column["hero"][slot]
            shown |= {
                "hero": HERO_NAMES[hero],
                "mana": round(column["mana"][slot], 1),
                "max_mana": column["max_mana"][slot],
                "level": column["level"][slot],
                "kills": column["kills"][slot],
                "deaths": column["deaths"][slot],
                "strong": seconds("strong_until", slot),
                "shield": round(column["shield"][slot], 1)
                if seconds("shield_until", slot)
                else 0.0,
                "stunned": seconds("stunned_until", slot),
                "held": seconds("rooted_until", slot),  # by the feet: it can still fight
                "cracked": seconds("cracked_until", slot),  # the next attack on it strikes harder
                "items": [item.name.lower() for item in Item if owns(entities[slot], item)],
                # How much an enemy can spend is nobody's business either.
                "gold": int(column["gold"][slot]) if team in (None, teams[slot]) else None,
                "back_in": seconds("respawn_at", slot),
                "recall": seconds("recall_at", slot),  # until it is home, or 0
                "abilities": [
                    {"name": name, "wait": seconds(wait, slot)}
                    for name, wait in zip(ABILITIES[Hero(hero)], WAITS, strict=False)
                ],
                # The plans of the other team are nobody's business.
                "doing": _doing(live, slot, ids) if team in (None, teams[slot]) else None,
            }
        elif column["champion"][slot]:
            shown["champion"] = True
        units.append(shown)
    return {
        "type": "snapshot",
        "tick": match.tick,
        "time": match.tick / TICKS_PER_SECOND,
        "outcome": match.outcome.name.lower(),
        "siege": round(siege(rules, match.tick), 2),  # how much more buildings suffer by now
        "units": units,
        "hidden": hidden,  # enemy heroes somewhere out of sight: what the score would tell
        "lances": [
            {
                "id": owner,
                "team": teams[owner],
                "speed": float(missile(column["hero"][owner], rules)[0]),
                "x": round(x, 3),
                "y": round(y, 3),
                "aim_x": round(aim_x, 3),
                "aim_y": round(aim_y, 3),
            }
            for owner, (x, y, aim_x, aim_y, left) in enumerate(match.projectiles.tolist())
            if left > 0.0 and (team is None or sees_place(entities, rules, team, x, y))
        ],
        "ultimates": [
            {
                "id": slot,
                "hero": HERO_NAMES[column["hero"][slot]],
                "team": teams[slot],
                "x": round(x, 3),
                "y": round(y, 3),
                "left": seconds("ultimate_until", slot),
            }
            for slot, (x, y) in enumerate(
                zip(column["ultimate_x"], column["ultimate_y"], strict=True)
            )
            if column["ultimate_until"][slot] > match.tick
            and (team in (None, teams[slot]) or sees_place(entities, rules, team, x, y))
        ],
        "events": [
            {
                "kind": EVENT_NAMES[kind],
                "source": ids[source] if source >= 0 else -1,
                "target": ids[target] if target >= 0 else -1,
                "amount": amount,
            }
            | ({"action": _name_of(match, source, action)} if kind == EventKind.DAMAGE else {})
            for kind, source, target, amount, action in match.events.tolist()
            if seen(source) and seen(target)
        ],
    }


def _name_of(match: MatchState, slot: int, action: int) -> str:
    """The name of an ability, or that of the action itself."""
    if not Action.ABILITY_1 <= action <= Action.RECALL:
        return Action(action).name.lower()
    return ABILITIES[Hero(int(match.entities["hero"][slot]))][action - Action.ABILITY_1]


def _doing(live: Shown, slot: int, ids: list[int]) -> Message:
    move_x, move_y, _, _, action, target = live.commands[slot].item()
    return {
        "action": _name_of(live.match, slot, action),
        "target": ids[target] if action == Action.ATTACK and target >= 0 else -1,
        "walking": bool(move_x or move_y),
    }


def stats(counted: npt.NDArray[np.float64]) -> Message:
    """What each hero did so far. Once a second for spectators, for players after the match."""
    return {
        "type": "stats",
        "heroes": [
            {name: round(row[STATS.index(name)]) for name in SHOWN_STATS}
            for row in counted.tolist()
        ],
    }
