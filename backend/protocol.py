"""The messages that a client receives, as plain data for JSON. Change them, change PROTOCOL."""

from typing import Any

from backend.live import LiveMatch
from simulation import EventKind, Kind
from simulation.config import DT, TICKS_PER_SECOND

PROTOCOL = 1

type Message = dict[str, Any]


def welcome(live: LiveMatch) -> Message:
    """Sent first, and again whenever a new match starts: everything that does not change."""
    config = live.match.config
    return {
        "type": "welcome",
        "protocol": PROTOCOL,
        "tick_seconds": DT,
        "names": list(live.names),
        "seed": live.seed,
        "time_limit": config.time_limit,
        "map": {
            "half_length": config.half_length,
            "half_width": config.half_width,
            "fountain_x": config.hero_spawn_x,
            "fountain_radius": config.fountain_radius,
        },
    }


def snapshot(live: LiveMatch) -> Message:
    """Sent after every tick: all living units, dead heroes, and what just happened."""
    match = live.match
    units = []
    for slot, unit in enumerate(match.entities):
        kind = Kind(int(unit["kind"]))
        if unit["hp"] <= 0.0 and kind != Kind.HERO:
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
        }
        if kind == Kind.HERO:
            shown |= {
                "mana": round(float(unit["mana"]), 1),
                "max_mana": float(unit["max_mana"]),
                "level": int(unit["level"]),
                "kills": int(unit["kills"]),
                "deaths": int(unit["deaths"]),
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
        "lances": [
            {
                "id": owner,
                "team": int(match.entities["team"][owner]),
                **{k: round(float(lance[k]), 3) for k in ("x", "y", "aim_x", "aim_y")},
            }
            for owner, lance in enumerate(match.projectiles)
            if lance["left"] > 0.0
        ],
        "events": [
            {
                "kind": EventKind(int(event["kind"])).name.lower(),
                "source": unit_id(live, int(event["source"])),
                "target": unit_id(live, int(event["target"])),
                "amount": float(event["amount"]),
            }
            for event in match.events
        ],
    }


def unit_id(live: LiveMatch, slot: int) -> int:
    """Minions use slots again, so a number that belongs to one unit only. -1 is nobody."""
    if slot < 0:
        return -1
    entities = live.match.entities
    return int(entities["spawned_at"][slot]) * len(entities) + slot
