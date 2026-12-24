"""The messages that a client receives, as plain data for JSON. Change them, change PROTOCOL."""

from typing import Any, Protocol

from simulation import EventKind, Kind, MatchConfig, MatchState
from simulation.config import DT, TICKS_PER_SECOND
from simulation.lanes import BEND, lane_y
from simulation.match import lane_centres
from simulation.vision import sees, sees_place, sight

PROTOCOL = 4

type Message = dict[str, Any]


class Shown(Protocol):
    """A match that clients can watch: played live, or from a recording."""

    names: tuple[str, ...]
    seed: int
    match: MatchState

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
        "map": {
            "half_length": config.half_length,
            "half_width": config.half_width,
            "fog": bool(config.fog),
            "lanes": [
                [[x, lane_y(centre, x, live.match.rules)] for x in _turns(config)]
                for centre in lane_centres(config)
            ],
            "fountain_x": config.hero_spawn_x,
            "fountain_radius": config.fountain_radius,
        },
    }


def _turns(config: MatchConfig) -> list[float]:
    """The x of every point where a lane may change its direction, from blue to red."""
    bend = config.tower_x + BEND
    return [-config.base_x, -bend, bend, config.base_x]


def snapshot(live: Shown, team: int | None = None) -> Message:
    """Sent after every tick: living units, dead heroes, and what just happened.

    For a player it leaves out what their team does not see. Without a team, it holds everything.
    """
    match = live.match
    entities, rules = match.entities, match.rules

    def seen(slot: int) -> bool:
        return team is None or slot < 0 or bool(sees(entities, rules, team, slot))

    units, hidden = [], []
    for slot, unit in enumerate(entities):
        kind = Kind(int(unit["kind"]))
        alive = unit["hp"] > 0.0
        if not alive and kind != Kind.HERO:
            continue
        if alive and not seen(slot):
            if kind == Kind.HERO:
                score = {name: int(unit[name]) for name in ("team", "level", "kills", "deaths")}
                hidden.append({"id": slot} | score)
            continue
        shown: Message = {
            "id": unit_id(live, slot),
            "kind": kind.name.lower(),
            "team": int(unit["team"]),
            "x": round(float(unit["x"]), 3),
            "y": round(float(unit["y"]), 3),
            "hp": round(float(unit["hp"]), 1),
            "max_hp": float(unit["max_hp"]),
            "radius": float(unit["radius"]),
            "reach": float(unit["attack_range"]),
            "sight": sight(unit, rules),
        }
        if kind == Kind.HERO:
            shown |= {
                "mana": round(float(unit["mana"]), 1),
                "max_mana": float(unit["max_mana"]),
                "level": int(unit["level"]),
                "kills": int(unit["kills"]),
                "deaths": int(unit["deaths"]),
                "strong": round(max(int(unit["strong_until"]) - match.tick, 0) * DT, 2),
                "waits": {
                    name: round(max(int(unit[field]) - match.tick, 0) * DT, 2)
                    for name, field in (
                        ("lance", "ability_1_ready"),
                        ("slipstep", "ability_2_ready"),
                        ("respawn", "respawn_at"),
                    )
                },
            }
        units.append(shown)
    return {
        "type": "snapshot",
        "tick": match.tick,
        "time": match.tick / TICKS_PER_SECOND,
        "outcome": match.outcome.name.lower(),
        "units": units,
        "hidden": hidden,  # enemy heroes somewhere out of sight: what the score would tell
        "lances": [
            {
                "id": owner,
                "team": int(match.entities["team"][owner]),
                **{k: round(float(lance[k]), 3) for k in ("x", "y", "aim_x", "aim_y")},
            }
            for owner, lance in enumerate(match.projectiles)
            if lance["left"] > 0.0
            and (team is None or sees_place(entities, rules, team, lance["x"], lance["y"]))
        ],
        "events": [
            {
                "kind": EventKind(int(event["kind"])).name.lower(),
                "source": unit_id(live, int(event["source"])),
                "target": unit_id(live, int(event["target"])),
                "amount": float(event["amount"]),
            }
            for event in match.events
            if seen(int(event["source"])) and seen(int(event["target"]))
        ],
    }


def unit_id(live: Shown, slot: int) -> int:
    """Minions use slots again, so a number that belongs to one unit only. -1 is nobody."""
    if slot < 0:
        return -1
    entities = live.match.entities
    return int(entities["spawned_at"][slot]) * len(entities) + slot
