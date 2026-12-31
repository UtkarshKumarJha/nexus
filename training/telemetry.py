"""What each hero did in a match. Measured to find bad habits, never rewarded."""

import numpy as np
import numpy.typing as npt
from numba import njit

from environment.rewards import is_lance_hit
from simulation.combat import gap, is_building
from simulation.contracts import NEUTRAL, Action, EventKind, Hero, Kind, Records
from simulation.items import owned
from simulation.movement import at_home

STATS = (
    "hero_damage",
    "minion_damage",
    "building_damage",
    "creature_damage",
    "lances",
    "lances_that_hit_the_hero",
    "slipsteps",
    "other_abilities",  # the first two of heroes besides Kestrel
    "ultimates",
    "self_heals",
    "area_heals",
    "recalls",  # begun
    "came_home",  # by a recall that nobody broke
    "self_heals_when_low",  # below half of its hp
    "healing",  # hp that abilities gave back to heroes
    "kills",
    "kills_after_the_tower_fell",
    "kills_together",  # with a teammate close to the victim
    "assists",  # hurt a hero shortly before somebody else of the team killed it, in training only
    "wardens",  # defeated
    "deaths",
    "idle_ticks",  # alive, ordered neither to walk nor to act
    "fountain_ticks",  # alive, within reach of the own fountain
    "together_ticks",  # alive, with a teammate close by
    "tower_damage_taken",  # and from the base
    "ticks",
    "level",  # at the end
    "gold",  # earned by kills
    "items",  # at the end
    "fractures",  # attacks that struck where an ability had just hit
    "shared_fractures",  # where it was the ability of a teammate
)
(
    HERO,
    MINION,
    BUILDING,
    CREATURE,
    LANCES,
    HITS,
    SLIPSTEPS,
    OTHERS,
    ULTIMATES,
    SELF_HEALS,
    AREA_HEALS,
    RECALLS,
    CAME_HOME,
    LOW_HEALS,
    HEALING,
    KILLS,
    LATE_KILLS,
    JOINT_KILLS,
    ASSISTS,
    WARDENS,
    DEATHS,
    IDLE,
    FOUNTAIN,
    TOGETHER,
    TOWER_FIRE,
    TICKS,
    LEVEL,
    GOLD,
    ITEMS,
    FRACTURES,
    SHARED_FRACTURES,
) = range(len(STATS))
CLOSE = 8.0  # between two bodies: about as far as a hero can strike


@njit(cache=True)
def record(
    entities: Records,
    commands: Records,
    events: Records,
    used: int,
    rules: np.void,
    stats: npt.NDArray[np.float64],
) -> None:
    """Add one tick to the stats of every seat, shape (seat, len(STATS))."""
    seats = len(stats)
    for i in range(used):
        event = events[i]
        source, target = event["source"], event["target"]
        if event["kind"] == EventKind.CAST:
            action = int(event["amount"])
            if action >= Action.ULTIMATE:
                column = ULTIMATES + action - Action.ULTIMATE
            elif entities[source]["hero"] == Hero.KESTREL:
                column = LANCES if action == Action.ABILITY_1 else SLIPSTEPS
            else:
                column = OTHERS
            stats[source, column] += 1.0
        elif event["kind"] == EventKind.RECALL:
            stats[source, CAME_HOME] += 1.0
        elif event["kind"] == EventKind.GOLD:
            stats[target, GOLD] += event["amount"]
        elif event["kind"] == EventKind.FRACTURE:
            stats[source, FRACTURES] += 1.0
            stats[source, SHARED_FRACTURES] += entities[target]["cracked_by"] != source
        elif event["kind"] == EventKind.HEAL:
            stats[source, HEALING] += event["amount"] if target < seats else 0.0
            cast = events[i - 1]  # Renew heals right after it was cast
            if cast["kind"] == EventKind.CAST and int(cast["amount"]) == Action.SELF_HEAL:
                before = entities[source]["hp"] - event["amount"]
                stats[source, LOW_HEALS] += before < 0.5 * entities[source]["max_hp"]
        elif event["kind"] == EventKind.DAMAGE and source < seats:
            kind = entities[target]["kind"]
            column = HERO if kind == Kind.HERO else MINION if kind == Kind.MINION else BUILDING
            if entities[target]["team"] == NEUTRAL:
                column = CREATURE
            stats[source, column] += event["amount"]
            if is_lance_hit(entities, event):
                stats[source, HITS] += 1.0
        elif event["kind"] == EventKind.DAMAGE and target < seats:
            if is_building(entities[source]):
                stats[target, TOWER_FIRE] += event["amount"]
        elif event["kind"] == EventKind.DEATH and target < seats:
            stats[target, DEATHS] += 1.0
            if source < seats:
                stats[source, KILLS] += 1.0
                stats[source, LATE_KILLS] += 1.0 if lost_a_tower(entities, target) else 0.0
                stats[source, JOINT_KILLS] += 1.0 if has_ally(entities, source, target) else 0.0
        elif event["kind"] == EventKind.DEATH and 0 <= source < seats:
            stats[source, WARDENS] += 1.0 if entities[target]["kind"] == Kind.WARDEN else 0.0
    for seat in range(seats):
        hero, command = entities[seat], commands[seat]
        stats[seat, TICKS] += 1.0
        stats[seat, LEVEL], stats[seat, ITEMS] = hero["level"], owned(hero)
        if hero["hp"] <= 0.0:
            continue
        still = command["move_x"] == 0.0 and command["move_y"] == 0.0
        if still and command["action"] == Action.NONE:
            stats[seat, IDLE] += 1.0
        if at_home(hero, rules):
            stats[seat, FOUNTAIN] += 1.0
        if has_ally(entities, seat, seat):
            stats[seat, TOGETHER] += 1.0


@njit(cache=True)
def has_ally(entities: Records, hero: int, place: int) -> bool:
    """Whether a living teammate of this hero is close to where the unit in slot `place` is."""
    for other in range(len(entities)):
        ally = entities[other]
        if (
            ally["kind"] == Kind.HERO
            and ally["hp"] > 0.0
            and other != hero
            and ally["team"] == entities[hero]["team"]
            and gap(ally, entities[place]) <= CLOSE
        ):
            return True
    return False


@njit(cache=True)
def lost_a_tower(entities: Records, hero: int) -> bool:
    for unit in entities:
        if unit["kind"] == Kind.TOWER and unit["team"] == entities[hero]["team"]:
            if unit["hp"] <= 0.0:
                return True
    return False
