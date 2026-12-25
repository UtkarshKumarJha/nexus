"""What one hero sees, as numbers of roughly -1 to 1.

Every hero sees itself attacking towards positive x: positions are multiplied by -1 for red. The two
teams are exact mirrors, so one policy can play both.
"""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.abilities import price
from simulation.combat import can_attack, gap
from simulation.contracts import NEUTRAL, Action, Kind, Records
from simulation.levels import experience_for
from simulation.movement import side
from simulation.vision import sees_place, visible

type Floats = npt.NDArray[np.float32]
type Slots = npt.NDArray[np.int64]
type Flags = npt.NDArray[np.bool_]

MINION_ROWS = 5
CREATURE_ROWS = 2  # only on maps with a jungle, among the enemies
OFFSET_SCALE = 15.0  # about the width of a screen
SPEED_SCALE = 10.0  # walking is 0.35, a dash 1.75
LIMIT = 7.0  # no value lies outside -LIMIT to LIMIT, even from corner to corner

MATCH = ("time_left", "next_wave", "own_base_exposed", "enemy_base_exposed")
SELF = (
    *("hp", "mana", "x", "y", "vx", "vy"),
    *("attack_wait", "lance_wait", "slipstep_wait", "lock_left"),
    *("alive", "respawn_left", "in_tower_reach", "targeted_by_tower", "level", "next_level"),
)
ENEMY = ("present", "hp", "dx", "dy", "gap", "in_reach")
ENEMY_HERO = ("level", "vx", "vy", "lance", "lance_dx", "lance_dy", "lance_aim_x", "lance_aim_y")
ALLY = ("present", "hp", "dx", "dy", "gap")
# About every hero, but only on the large map.
LARGE_MAP = ("kestrel", "bastion", "willow", "strong", "held", "shield")


def row_names(entities: Records, slot: int, team: int) -> list[str]:
    """What each row of `find_rows` stands for. Creatures are listed with the enemies."""
    names = []
    for kind, label in ((Kind.HERO, "hero"), (Kind.TOWER, "tower"), (Kind.BASE, "base")):
        slots = np.flatnonzero((entities["kind"] == kind) & (entities["team"] == team))
        names += [f"{label}_{i}" for i, other in enumerate(slots) if other != slot]
        if kind == Kind.HERO:
            names += [f"minion_{i}" for i in range(MINION_ROWS)]
    if team != entities["team"][slot] and has_jungle(entities):
        names += [f"creature_{i}" for i in range(CREATURE_ROWS)]
    return names


def has_jungle(entities: Records) -> bool:
    return bool((entities["team"] == NEUTRAL).any())


def feature_names(entities: Records, slot: int = 0) -> list[str]:
    """The meaning of every number in an observation, in order."""
    team = int(entities["team"][slot])
    enemies = row_names(entities, slot, 1 - team)
    return [
        *MATCH,
        *(f"self.{name}" for name in SELF),
        *(f"enemy.{row}.{name}" for row in enemies for name in ENEMY),
        *(
            f"enemy.{row}.{name}"
            for row in enemies
            if row.startswith("hero")
            for name in ENEMY_HERO
        ),
        *(f"ally.{row}.{name}" for row in row_names(entities, slot, team) for name in ALLY),
        *(_large_map_names(entities, slot) if has_jungle(entities) else []),
    ]


def _large_map_names(entities: Records, slot: int) -> list[str]:
    """Who each hero is and what affects it, and which enemies are hidden."""
    team = int(entities["team"][slot])
    enemies = [r for r in row_names(entities, slot, 1 - team) if r.startswith("hero")]
    allies = [r for r in row_names(entities, slot, team) if r.startswith("hero")]
    enemies_, allies_ = [f"enemy.{row}" for row in enemies], [f"ally.{row}" for row in allies]
    return [
        *(f"{who}.{name}" for who in ("self", *enemies_, *allies_) for name in LARGE_MAP),
        *(f"enemy.{row}.hidden" for row in enemies),
    ]


@njit
def find_rows(entities: Records, seen: Flags, slot: int, team: int, rows: Slots) -> None:
    """The slots of a team's units in a fixed order, or -1 for those not in `seen`.

    Heroes, then the nearest minions, then towers and the base, then the nearest creatures if
    there is room for them. `slot` itself is left out. `seen` comes from `simulation.vision`.
    """
    me, row = entities[slot], 0
    for other in range(len(entities)):
        unit = entities[other]
        if unit["kind"] == Kind.HERO and unit["team"] == team and other != slot:
            rows[row] = other if seen[other] else -1
            row += 1
    nearest(entities, seen, me, team, rows[row : row + MINION_ROWS])
    row += MINION_ROWS
    for kind in (Kind.TOWER, Kind.BASE):
        for other in range(len(entities)):
            unit = entities[other]
            if unit["kind"] == kind and unit["team"] == team:
                rows[row] = other if seen[other] else -1
                row += 1
    if row < len(rows):
        nearest(entities, seen, me, NEUTRAL, rows[row:])


@njit
def nearest(entities: Records, seen: Flags, me: np.void, team: int, rows: Slots) -> None:
    """The slots of a team's minions, or of creatures, that are seen. Nearest first."""
    distances = np.full(len(rows), np.inf)
    rows[:] = -1
    for other in range(len(entities)):
        unit = entities[other]
        if unit["team"] != team or not seen[other]:
            continue
        if team != NEUTRAL and unit["kind"] != Kind.MINION:
            continue
        distance, new = gap(me, unit), other
        for place in range(len(rows)):
            if distance < distances[place]:
                distance, distances[place] = distances[place], distance
                new, rows[place] = rows[place], new


@njit
def observe(
    entities: Records,
    projectiles: Records,
    rules: np.void,
    tick: int,
    slot: int,
    seen: Flags,
    enemies: Slots,
    allies: Slots,
    out: Floats,
) -> None:
    """Fill `out` with what this hero sees. The rows come from `find_rows`."""
    out[:] = 0.0
    me = entities[slot]
    k = _match_and_self(entities, rules, tick, slot, out)
    for other in enemies:
        if other >= 0:
            _unit(me, entities[other], out[k:])
            out[k + 5] = can_attack(entities, slot, other)
        k += len(ENEMY)
    for other in range(len(projectiles)):
        enemy, lance = entities[other], projectiles[other]
        if enemy["team"] == me["team"]:
            continue
        forward = -side(me)
        if seen[other]:
            out[k] = enemy["level"] / rules["max_level"]
            out[k + 1] = enemy["vx"] * forward / SPEED_SCALE
            out[k + 2] = enemy["vy"] * forward / SPEED_SCALE
        if lance["left"] > 0.0 and sees_place(entities, rules, me["team"], lance["x"], lance["y"]):
            out[k + 3] = 1.0
            out[k + 4] = (lance["x"] - me["x"]) * forward / OFFSET_SCALE
            out[k + 5] = (lance["y"] - me["y"]) * forward / OFFSET_SCALE
            out[k + 6], out[k + 7] = lance["aim_x"] * forward, lance["aim_y"] * forward
        k += len(ENEMY_HERO)
    for other in allies:
        if other >= 0:
            _unit(me, entities[other], out[k:])
        k += len(ALLY)
    if k == len(out):
        return  # the small map: everyone is Kestrel, and nothing hides or changes it
    _affected(me, rules, tick, out[k:])
    k += len(LARGE_MAP)
    for allies_turn in (False, True):
        for other in range(len(projectiles)):
            hero = entities[other]
            if other != slot and (hero["team"] == me["team"]) == allies_turn:
                if seen[other] or hero["hp"] <= 0.0:
                    _affected(hero, rules, tick, out[k:])
                else:
                    out[k + hero["hero"]] = 1.0  # who plays is no secret
                k += len(LARGE_MAP)
    for other in range(len(projectiles)):
        if entities[other]["team"] != me["team"]:
            out[k] = entities[other]["hp"] > 0.0 and not seen[other]
            k += 1


@njit
def _affected(hero: np.void, rules: np.void, tick: int, out: Floats) -> None:
    out[hero["hero"]] = 1.0
    out[3] = _wait(hero["strong_until"], tick, rules["blessing_time"])
    out[4] = _wait(max(hero["stunned_until"], hero["rooted_until"]), tick, rules["snare_root"])
    if tick < hero["shield_until"]:
        out[5] = hero["shield"] / rules["bulwark_shield"]


@njit
def _match_and_self(entities: Records, rules: np.void, tick: int, slot: int, out: Floats) -> int:
    me = entities[slot]
    forward = -side(me)
    own_exposed, enemy_exposed, in_reach, targeted = False, False, False, False
    for other in range(len(entities)):
        tower = entities[other]
        if tower["kind"] != Kind.TOWER:
            continue
        fallen = tower["hp"] <= 0.0
        if tower["team"] == me["team"]:
            own_exposed |= fallen
        else:
            enemy_exposed |= fallen
            in_reach |= can_attack(entities, other, slot)
            targeted |= not fallen and tower["target"] == slot
    alive, level = me["hp"] > 0.0, me["level"]
    longest_death = rules["respawn_time"] + (level - 1) * rules["respawn_per_level"]
    reached = experience_for(level, rules["level_experience"])
    needed = experience_for(level + 1, rules["level_experience"]) - reached
    values = (
        1.0 - tick / rules["time_limit"],
        1.0 - (tick % rules["wave_interval"]) / rules["wave_interval"],
        1.0 * own_exposed,
        1.0 * enemy_exposed,
        me["hp"] / me["max_hp"],
        me["mana"] / max(me["max_mana"], 1.0),
        me["x"] * forward / rules["half_length"],
        me["y"] * forward / rules["half_width"],
        me["vx"] * forward / SPEED_SCALE,
        me["vy"] * forward / SPEED_SCALE,
        _wait(me["attack_ready"], tick, me["attack_period"]),
        _wait(me["ability_1_ready"], tick, price(me["hero"], Action.ABILITY_1, rules)[1]),
        _wait(me["ability_2_ready"], tick, price(me["hero"], Action.ABILITY_2, rules)[1]),
        _wait(me["locked_until"], tick, rules["attack_lock"] + 1),
        1.0 * alive,
        0.0 if alive else _wait(me["respawn_at"], tick, longest_death),
        1.0 * in_reach,
        1.0 * targeted,
        level / rules["max_level"],
        min((me["experience"] - reached) / needed, 1.0),
    )
    for i in range(len(values)):
        out[i] = values[i]
    return len(values)


@njit
def _wait(ready: int, tick: int, longest: int) -> float:
    """How much of a waiting time is left: 0 is ready, 1 is just started."""
    return min(max(ready - tick, 0) / max(longest, 1), 1.0)


@njit
def _unit(me: np.void, unit: np.void, out: Floats) -> None:
    forward = -side(me)
    out[0], out[1] = 1.0, unit["hp"] / unit["max_hp"]
    out[2] = (unit["x"] - me["x"]) * forward / OFFSET_SCALE
    out[3] = (unit["y"] - me["y"]) * forward / OFFSET_SCALE
    out[4] = max(gap(me, unit), 0.0) / OFFSET_SCALE


def observation(
    entities: Records, projectiles: Records, rules: np.void, tick: int, slot: int
) -> Floats:
    """One hero's observation, for use outside a compiled loop."""
    team = int(entities["team"][slot])
    enemies = np.zeros(len(row_names(entities, slot, 1 - team)), np.int64)
    allies = np.zeros(len(row_names(entities, slot, team)), np.int64)
    seen = visible(entities, rules, team)
    find_rows(entities, seen, slot, 1 - team, enemies)
    find_rows(entities, seen, slot, team, allies)
    out = np.zeros(len(feature_names(entities, slot)), np.float32)
    observe(entities, projectiles, rules, tick, slot, seen, enemies, allies, out)
    return out
