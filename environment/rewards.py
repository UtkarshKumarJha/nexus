"""What agents are rewarded for: winning, and small hints on the way there.

The hints are potential-based (Ng, Harada and Russell, 1999). A state is scored by how far ahead a
hero and its team are, and only the change of that score is paid. Over a match the discounted hints
cancel out exactly, so they can guide an agent but never make it prefer anything over winning.

Winning and buildings count for the whole team. Hp, deaths and levels are the hero's own, compared
with the average enemy, so that each hero feels what it did itself. All rewards of both teams add up
to zero.

A building has as much hp as in a duel for each hero of a team, and its hints count as many times.
So the same damage to a building is worth the same to a hero in a team of any size.

`points` is another way, on trial in training: fixed prices for what heroes achieve. These are never
paid back, so they can make an agent prefer something over winning.
"""

import numpy as np
import numpy.typing as npt
from numba import njit

from simulation.abilities import price, touches
from simulation.combat import gap, is_building
from simulation.config import DT, to_ticks
from simulation.contracts import NEUTRAL, Action, EventKind, Hero, Kind, Outcome, Records, Team
from simulation.items import cost, haste
from simulation.levels import progress
from simulation.movement import at_home

type Parts = npt.NDArray[np.float64]
type Ticks = npt.NDArray[np.int64]

HINTS = ("base", "tower", "hero_hp", "deaths", "levels")
PARTS = ("win", *HINTS, "abilities", "items")
WEIGHTS = (0.30, 0.20, 0.05, 0.02, 0.02)  # of the hints; a win is worth 1

# Instead of the hints.
ACHIEVEMENTS = ("base", "tower", "hero_damage", "kills", "minions", "abilities", "items")
PRICES = (20.0, 10.0, 5.0, 5.0, 1.0)  # in points; damage: for the full hp of a hero
DEATH = 5.0  # points a hero loses by dying, whoever killed it, when losses count
TOGETHER = 2.0  # points for everyone with a hand in a kill, if it took more than one
SHARE = 0.3  # points for hurting a minion that dies, for everyone but who killed it
WATCHED = 1.0  # points lost for standing by while an enemy hero kills a teammate
RECENT = to_ticks(5.0)  # a hero had a hand in what it hurt so shortly before
NEVER = -(10**9)  # the tick of what has not happened
POINT = 0.02  # so a tower is worth as much as with hints
# A hero alone at a tower deals 5.5% of its hp a second and loses 20% of its own. Hitting it has to
# pay more than that costs, or agents never come near: 1.1 points a second against 0.5.
TOWER_DAMAGE = 20.0  # points for all hp of a tower or base, on top of its price when it falls
TOWER_FIRE = 2.5  # points a hero loses for its full hp in damage by towers and bases
RECOVERY = 2.0  # points for its full hp of healing at home, while it is low
LOW = 0.4  # share of hp
FOLLOW_UP = 0.5  # points for a Lance that hits a hero right after a Slipstep. A miss earns nothing
RIGHT_AFTER = to_ticks(1.5)  # between the two casts
# What abilities do besides damage, which is paid like any other. In points for the full hp of a
# hero, and always less than the 5 for hurting one: getting hurt in order to heal never pays.
RENEW = 1.6  # below half of its hp, and twice that below 30%
WASTED = 0.4  # points lost for a Renew that heals nothing. Part of it, if part is wasted
SHARED_SELF = 0.8  # by Wellspring, Mend and Wildbloom for the caster, in the same two steps
SHARED = 1.5  # for a teammate, twice that below half of its hp, and three times below 30%
ABSORBED = 4.0  # by a Bulwark, for who raised it. The enemy is paid for this damage all the same
HELD = 0.4  # points for each second in which an enemy hero can do nothing. Half, if it can fight
CLOSE = 8.0  # between two bodies: about as far as a hero can strike
# Ideas of the owner, for `wise` rewards.
WEAK = 0.5  # damage to a hero pays so much more below half of its hp, and twice that below 30%
INVADER = (
    1.6  # points lost when an enemy minion comes to an own building. Hurting it wins them back
)
OUTNUMBERED = 3.0  # points lost for dying with more enemy heroes close by than own ones
UPPER_HAND = 1.0  # points for everyone with a hand in such a kill, on top of TOGETHER
REFILL = 1.0  # points for the full hp of healing at home, above LOW
MANA = 0.5  # points for all mana: abilities cost it, and home gives it back
EMPTY = 1.0  # points lost for an ultimate that reaches nobody
SPENT = 5.0  # points for each 1000 gold spent on items: gold that is kept helps nobody


@njit(cache=True)
def standing(entities: Records, rules: np.void, slot: int, out: Parts) -> None:
    """How far ahead a hero is, one number per hint. Positive is good, an even match is zero."""
    totals = np.zeros((2, len(WEIGHTS)))  # enemies, own team
    heroes = rules["heroes_per_team"]
    for other in range(len(entities)):
        unit = entities[other]
        own = int(unit["team"] == entities[slot]["team"])
        health = unit["hp"] / max(unit["max_hp"], 1.0)
        if unit["kind"] == Kind.BASE:
            totals[own, 0] += health * heroes
        elif unit["kind"] == Kind.TOWER:
            totals[own, 1] += health * heroes
        elif unit["kind"] == Kind.HERO and (not own or other == slot):
            share = 1.0 if own else 1.0 / heroes
            totals[own, 2] += share * health
            totals[own, 3] -= share * unit["deaths"]
            totals[own, 4] += share * (unit["level"] + progress(unit, rules["level_experience"]))
    for hint in range(len(WEIGHTS)):
        out[hint] = WEIGHTS[hint] * (totals[1, hint] - totals[0, hint])


@njit(cache=True)
def reward(
    before: Parts, after: Parts, outcome: int, team: int, discount: float, out: Parts
) -> None:
    """The parts of one decision's reward, from the standing before and after it."""
    over = outcome != Outcome.ONGOING
    out[0] = 0.0
    if outcome in (Outcome.BLUE_WIN, Outcome.RED_WIN):
        won = (outcome == Outcome.BLUE_WIN) == (team == Team.BLUE)
        out[0] = 1.0 if won else -1.0
    for hint in range(len(WEIGHTS)):
        out[1 + hint] = (0.0 if over else discount * after[hint]) - before[hint]


@njit(cache=True)
def need(share: float) -> int:
    """How badly a hero with this share of its hp needs healing: 0, 1 or 2."""
    return int(share < 0.5) + int(share < 0.3)


@njit(cache=True)
def points(
    entities: Records,
    events: Records,
    used: int,
    losses: bool,
    earned: Parts,
    kill: float = PRICES[3],
    weak: float = 0.0,
) -> None:
    """Add what each hero achieved in one tick to `earned`, shape (hero, achievement).

    `weak` makes damage to a hero who is low on hp worth more, see WEAK.

    Buildings pay the whole team, a minion or hero whoever killed it. `teamwork` pays who helped.
    With `losses`, a team pays the same for its own buildings, and a hero for its own death.
    """
    heroes = len(earned)
    for event in events[:used]:
        source, target = event["source"], event["target"]
        if target < 0 or entities[target]["team"] == NEUTRAL:
            continue
        victim, by_hero = entities[target], 0 <= source < heroes
        if event["kind"] == EventKind.DAMAGE and by_hero and victim["kind"] == Kind.HERO:
            before = (victim["hp"] + event["amount"]) / victim["max_hp"]
            worth = PRICES[2] * (1.0 + weak * need(before))
            earned[source, 2] += POINT * worth * event["amount"] / victim["max_hp"]
        elif event["kind"] == EventKind.DEATH:
            if victim["kind"] in (Kind.BASE, Kind.TOWER):
                column = 0 if victim["kind"] == Kind.BASE else 1
                for hero in range(heroes):
                    if entities[hero]["team"] != victim["team"]:
                        earned[hero, column] += POINT * PRICES[column]
                    elif losses:
                        earned[hero, column] -= POINT * PRICES[column]
                continue
            if losses and target < heroes:
                earned[target, 3] -= POINT * DEATH
            if by_hero and victim["kind"] == Kind.MINION:
                earned[source, 4] += POINT * PRICES[4]
            elif by_hero:
                earned[source, 3] += POINT * kill


@njit(cache=True)
def teamwork(
    entities: Records,
    events: Records,
    used: int,
    tick: int,
    hurt: Ticks,
    assists: Parts,
    earned: Parts,
    own: Parts,
    share: float,
) -> None:
    """Pay teammates for what they did together in one tick, and count assists.

    `share` of the prices is paid: 0 pays nothing and still counts.

    Being there is not enough: only who hurt the victim shares in it. `hurt` remembers when, shape
    (unit, hero). Who stood by while an enemy hero killed a teammate, and hurt no enemy hero, loses
    points in `own`, so that no enemy is paid for it.
    """
    # shortcut: healing or shielding a teammate gives no share in its kills, only its own price.
    heroes, point = len(earned), POINT * share
    for event in events[:used]:
        if event["kind"] == EventKind.DAMAGE and 0 <= event["source"] < heroes:
            hurt[event["target"], event["source"]] = tick
    for event in events[:used]:
        if event["kind"] != EventKind.DEATH:
            continue
        source, target = event["source"], event["target"]
        victim, by_hero = entities[target], 0 <= source < heroes
        is_hero = victim["kind"] == Kind.HERO
        if is_hero or (victim["kind"] == Kind.MINION and victim["team"] != NEUTRAL):
            helpers = 0
            for hero in range(heroes):
                if (
                    hero != source
                    and entities[hero]["team"] != victim["team"]
                    and tick - hurt[target, hero] <= RECENT
                ):
                    earned[hero, 3 if is_hero else 4] += point * (TOGETHER if is_hero else SHARE)
                    assists[hero] += is_hero
                    helpers += 1
            if is_hero and by_hero and helpers:
                earned[source, 3] += point * TOGETHER
        if is_hero and by_hero:
            for hero in range(heroes):
                ally = entities[hero]
                if (
                    hero != target
                    and ally["team"] == victim["team"]
                    and ally["hp"] > 0.0
                    and gap(ally, victim) <= CLOSE
                    and tick - hurt[:heroes, hero].max() > RECENT
                ):
                    own[hero, 3] -= point * WATCHED
        if not is_hero:  # the next minion takes its place. A hero stays away longer than RECENT
            hurt[target] = NEVER


@njit(cache=True)
def abilities(
    entities: Records,
    events: Records,
    used: int,
    rules: np.void,
    tick: int,
    shields: Parts,
    earned: Parts,
) -> None:
    """Pay for what abilities did in one tick besides damage, for `careful` rewards.

    Only effects count, never the cast itself, or agents would cast for the sake of it. `shields`
    are those of the heroes before the tick. Used before `compete`: what one team gains here costs
    the other as much, so they cannot prolong a fight together to be paid for the healing.
    """
    heroes = len(earned)
    casting = np.zeros(heroes, np.int64)
    for event in events[:used]:
        source, target = event["source"], event["target"]
        if not 0 <= source < heroes:
            continue
        if event["kind"] == EventKind.CAST:
            casting[source] = int(event["amount"])
        if not 0 <= target < heroes:
            continue
        unit, paid = entities[target], 0.0
        if event["kind"] == EventKind.HEAL:
            healed = event["amount"] / unit["max_hp"]
            before = need(unit["hp"] / unit["max_hp"] - healed)
            if casting[source] == Action.SELF_HEAL:
                wasted = 1.0 - healed / rules["renew_share"]
                paid = RENEW * healed * before - WASTED * wasted
            elif source == target:
                paid = SHARED_SELF * healed * before
            else:
                paid = SHARED * healed * (1 + before)
        elif event["kind"] == EventKind.DAMAGE and unit["hp"] > 0.0:
            paid = HELD * held_for(entities[source]["hero"], event["action"], rules)
        earned[source, 5] += POINT * paid
    for hero in range(heroes):
        absorbed = shields[hero] - entities[hero]["shield"]
        if absorbed > 0.0:
            earned[entities[hero]["shield_by"], 5] += (
                POINT * ABSORBED * absorbed / entities[hero]["max_hp"]
            )


@njit(cache=True)
def held_for(hero: int, action: int, rules: np.void) -> float:
    """Seconds for which this blow of a hero holds its victim, counting half if it can fight."""
    if action == Action.ATTACK or hero == Hero.KESTREL:
        return 0.0
    first = action == Action.ABILITY_1
    if hero == Hero.BASTION:
        return float((rules["quake_stun"] if first else rules["avalanche_stun"]) * DT)
    return float((rules["snare_root"] if first else rules["wildbloom_root"]) * DT / 2)


@njit(cache=True)
def compete(entities: Records, earned: Parts) -> None:
    """Take from each hero what the average enemy earned, so that both teams add up to zero."""
    totals = np.zeros((2, earned.shape[1]))
    for hero in range(len(earned)):
        totals[entities[hero]["team"]] += earned[hero]
    for hero in range(len(earned)):
        earned[hero] -= totals[1 - entities[hero]["team"]] / (len(earned) // 2)


@njit(cache=True)
def pushing(entities: Records, events: Records, used: int, earned: Parts) -> None:
    """Pay each hero for hurting towers and bases in one tick, and take what they did to it.

    For `careful` rewards. A death that no hero caused costs here, others through `compete`.
    """
    heroes = len(earned)
    for event in events[:used]:
        source, target = event["source"], event["target"]
        if event["kind"] == EventKind.DAMAGE and 0 <= source < heroes:
            if is_building(entities[target]):
                column = 0 if entities[target]["kind"] == Kind.BASE else 1
                share = event["amount"] / entities[target]["max_hp"]
                earned[source, column] += POINT * TOWER_DAMAGE * share
        if not 0 <= target < heroes:
            continue
        if event["kind"] == EventKind.DAMAGE and is_building(entities[source]):
            earned[target, 2] -= POINT * TOWER_FIRE * event["amount"] / entities[target]["max_hp"]
        elif event["kind"] == EventKind.DEATH and not 0 <= source < heroes:
            earned[target, 3] -= POINT * DEATH


@njit(cache=True)
def is_lance_hit(entities: Records, event: np.void) -> bool:
    """Whether a Kestrel hurt a hero with a Lance."""
    return bool(
        event["kind"] == EventKind.DAMAGE
        and entities[event["target"]]["kind"] == Kind.HERO
        and entities[event["source"]]["kind"] == Kind.HERO
        and entities[event["source"]]["hero"] == Hero.KESTREL
        and event["action"] == Action.ABILITY_1
    )


@njit(cache=True)
def following_up(
    entities: Records, events: Records, used: int, rules: np.void, earned: Parts
) -> None:
    """Pay for a Slipstep that led to a hit with the Lance it made ready, for `careful` rewards.

    The dash itself earns nothing, or agents would dash for the sake of it.
    """
    for event in events[:used]:
        if not is_lance_hit(entities, event):
            continue
        hero = entities[event["source"]]
        thrown = hero["ability_1_ready"] - haste(hero, rules["lance_cooldown"], rules)
        dashed = hero["ability_2_ready"] - haste(hero, rules["slipstep_cooldown"], rules)
        if hero["ability_2_ready"] > 0 and 0 <= thrown - dashed <= RIGHT_AFTER:
            earned[event["source"], 5] += POINT * FOLLOW_UP


@njit(cache=True)
def shopping(events: Records, used: int, rules: np.void, own: Parts) -> None:
    """Pay for gold that was spent. A match brings only so much of it, so there is no farming."""
    for event in events[:used]:
        if event["kind"] == EventKind.BUY:
            own[event["source"], 6] += POINT * SPENT * cost(int(event["amount"]), rules) / 1000.0


@njit(cache=True)
def recovery(hero: np.void, hp_before: float, rules: np.void) -> float:
    """What a hero earns for healing at home since `hp_before`, up to where it is no longer low."""
    if hp_before <= 0.0 or not at_home(hero, rules):
        return 0.0
    healed = min(hero["hp"], LOW * hero["max_hp"]) - hp_before
    return float(POINT * RECOVERY * max(healed, 0.0) / hero["max_hp"])


@njit(cache=True)
def outnumbering(
    entities: Records, events: Records, used: int, tick: int, hurt: Ticks, earned: Parts, own: Parts
) -> None:
    """Dying alone against two costs more, and two who kill one alone earn more. After `teamwork`,
    which keeps `hurt` up to date."""
    heroes = len(earned)
    for event in events[:used]:
        target = event["target"]
        if event["kind"] != EventKind.DEATH or not 0 <= target < heroes:
            continue
        victim, near = entities[target], np.zeros(2, np.int64)
        near[victim["team"]] = 1
        for hero in range(heroes):
            if (
                hero != target
                and entities[hero]["hp"] > 0.0
                and gap(entities[hero], victim) <= CLOSE
            ):
                near[entities[hero]["team"]] += 1
        if near[1 - victim["team"]] <= near[victim["team"]]:
            continue
        own[target, 3] -= POINT * OUTNUMBERED
        for hero in range(heroes):
            if entities[hero]["team"] != victim["team"] and tick - hurt[target, hero] <= RECENT:
                earned[hero, 3] += POINT * UPPER_HAND


@njit(cache=True)
def is_invader(entities: Records, unit: int) -> bool:
    """Whether this is where a minion can be shot by a tower or base of its enemies."""
    minion = entities[unit]
    if minion["kind"] != Kind.MINION:
        return False
    for building in entities:
        if (
            is_building(building)
            and building["hp"] > 0.0
            and building["team"] != minion["team"]
            and gap(building, minion) <= building["attack_range"]
        ):
            return True
    return False


@njit(cache=True)
def defending(entities: Records, events: Records, used: int, debts: Parts, own: Parts) -> None:
    """Every enemy minion that comes to an own building costs the team points, and hurting it there
    wins them back. `debts` remembers for each minion what is left to win, as a share of its hp.

    Only so much is won as was lost, so letting waves come in to farm them never pays. The price is
    due once: if it was due every second, losing quickly would be better than defending.
    """
    heroes = len(own)
    for event in events[:used]:
        source, target = event["source"], event["target"]
        if event["kind"] == EventKind.DAMAGE and 0 <= source < heroes and debts[target] > 0.0:
            won = min(event["amount"] / entities[target]["max_hp"], debts[target])
            own[source, 4] += POINT * INVADER * won
            debts[target] = max(debts[target] - won, 1e-12)  # still there
    for unit in range(heroes, len(entities)):
        minion = entities[unit]
        now = minion["hp"] > 0.0 and is_invader(entities, unit)
        if now == (debts[unit] > 0.0):
            continue
        share = minion["hp"] / max(minion["max_hp"], 1.0)  # nothing, if it is dead
        change = -share if now else min(share, debts[unit])
        for hero in range(heroes):
            if entities[hero]["team"] != minion["team"]:
                own[hero, 4] += POINT * INVADER * change / (heroes // 2)
        debts[unit] = share if now else 0.0


@njit(cache=True)
def thrift(entities: Records, events: Records, used: int, rules: np.void, own: Parts) -> None:
    """Abilities cost their mana, and more if nobody is there for an ultimate or a Wellspring."""
    for i in range(used):
        event = events[i]
        action, slot = int(event["amount"]), event["source"]
        if event["kind"] != EventKind.CAST or action == Action.RECALL:
            continue
        me = entities[slot]
        mana, _ = price(me["hero"], action, rules)
        lost = MANA * mana / me["max_mana"]
        if action == Action.ULTIMATE and not is_of_use(entities, slot, rules):
            lost += EMPTY
        elif action == Action.AREA_HEAL:
            best = 0.0
            for heal in events[i + 1 : used]:
                if heal["kind"] == EventKind.HEAL and heal["source"] == slot:
                    unit = entities[heal["target"]]
                    if unit["kind"] == Kind.HERO:
                        best = max(best, heal["amount"] / unit["max_hp"])
            lost += WASTED * (1.0 - min(best / rules["wellspring_share"], 1.0))
        own[slot, 5] -= POINT * lost


@njit(cache=True)
def is_of_use(entities: Records, slot: int, rules: np.void) -> bool:
    """Whether an ultimate that has just begun has an enemy hero in its place or one step away from
    it, or for Willow, a hurt hero of its own team."""
    me = entities[slot]
    radius = rules["lancefall_radius"]
    if me["hero"] == Hero.BASTION:
        radius = rules["avalanche_radius"]
    elif me["hero"] == Hero.WILLOW:
        radius = rules["wildbloom_radius"]
    for unit in entities:
        if unit["kind"] != Kind.HERO or unit["hp"] <= 0.0:
            continue
        healed = me["hero"] == Hero.WILLOW and unit["hp"] < unit["max_hp"]
        if (unit["team"] != me["team"] or healed) and touches(
            unit, me["ultimate_x"], me["ultimate_y"], radius + 1.0
        ):
            return True
    return False


@njit(cache=True)
def refill(hero: np.void, hp_before: float, mana_before: float, rules: np.void) -> float:
    """What a hero earns at home for hp above LOW and for mana: something to do when nothing else
    is. A wave of minions pays more."""
    if hp_before <= 0.0 or not at_home(hero, rules):
        return 0.0
    healed = hero["hp"] - max(hp_before, LOW * hero["max_hp"])
    filled = hero["mana"] - mana_before
    return float(
        POINT
        * (REFILL * max(healed, 0.0) / hero["max_hp"] + MANA * max(filled, 0.0) / hero["max_mana"])
    )
