import numpy as np
import pytest

from agents.scripted import Bot, hunter, pusher, random
from environment.rewards import (
    ACHIEVEMENTS,
    EMPTY,
    HINTS,
    INVADER,
    LOW,
    MANA,
    NEVER,
    OUTNUMBERED,
    PARTS,
    POINT,
    RECENT,
    REFILL,
    SHARE,
    UPPER_HAND,
    WASTED,
    WATCHED,
    WEAK,
    WEIGHTS,
    compete,
    defending,
    following_up,
    outnumbering,
    points,
    pushing,
    recovery,
    refill,
    reward,
    standing,
    teamwork,
    thrift,
)
from simulation import (
    COMMAND,
    DECISION_TICKS,
    EVENT,
    Action,
    EventKind,
    Kind,
    MatchConfig,
    MatchState,
    Outcome,
    Team,
    new_match,
    step,
)
from simulation.config import three_lanes
from tests.helpers import (
    BLUE_BASE,
    BLUE_HERO,
    RED_BASE,
    RED_HERO,
    RED_TOWER,
    STAY,
    Order,
    lance,
    place,
    play,
    slipstep,
)

DISCOUNT = 0.995


def score(state: MatchState, slot: int = 0) -> dict[str, float]:
    out = np.zeros(len(HINTS))
    standing(state.entities, state.rules, slot, out)
    return dict(zip(HINTS, out.tolist(), strict=True))


def test_an_even_match_scores_zero(match: MatchState) -> None:
    assert set(score(match).values()) == {0.0}


@pytest.mark.parametrize(
    ("slot", "hint", "expected"),
    [
        (RED_BASE, "base", 0.15),
        (BLUE_BASE, "base", -0.15),
        (RED_TOWER, "tower", 0.10),
        (RED_HERO, "hero_hp", 0.025),
    ],
)
def test_each_hint_reacts_only_to_its_own_unit(
    match: MatchState, slot: int, hint: str, expected: float
) -> None:
    match.entities["hp"][slot] /= 2
    assert score(match) == pytest.approx(dict.fromkeys(HINTS, 0.0) | {hint: expected})


def test_experience_counts_before_it_makes_a_level(match: MatchState) -> None:
    match.entities["experience"][0] = 50.0  # half of the way to level 2
    assert score(match)["levels"] == pytest.approx(0.5 * WEIGHTS[4])


def test_a_hero_answers_for_itself_and_everyone_for_the_buildings() -> None:
    match = new_match(MatchConfig(heroes_per_team=2), 0)
    units = match.entities
    units["hp"][0], units["deaths"][2], units["level"][1] = 300.0, 1, 3  # two blue, one red hero
    units["experience"][1] = 300.0  # as much as level 3 takes
    units["hp"][5] = 1000.0  # half of red's tower
    own = [score(match, slot) for slot in range(4)]
    assert [round(hero["hero_hp"], 4) for hero in own] == [-0.025, 0.0125, 0.0, 0.0125]
    assert [round(hero["deaths"], 4) for hero in own] == [0.0, 0.01, -0.02, 0.01]
    assert [round(hero["levels"], 4) for hero in own] == [-0.02, 0.04, -0.02, 0.0]
    assert [round(hero["tower"], 4) for hero in own] == [0.2, -0.2, 0.2, -0.2]
    for hint in HINTS:
        assert sum(hero[hint] for hero in own) == pytest.approx(0.0)


@pytest.mark.parametrize("rules", [MatchConfig(), MatchConfig(heroes_per_team=2), three_lanes(5)])
def test_damage_to_a_building_is_worth_the_same_in_every_team(rules: MatchConfig) -> None:
    match = new_match(rules, 0)
    for kind, hint in ((Kind.TOWER, "tower"), (Kind.BASE, "base")):
        enemy = (match.entities["kind"] == kind) & (match.entities["team"] == Team.RED)
        match.entities["hp"][np.flatnonzero(enemy)[0]] -= 100.0
        full = {"tower": 1000.0, "base": 1500.0}[hint]
        assert score(match)[hint] == pytest.approx(WEIGHTS[HINTS.index(hint)] * 100.0 / full)


def test_deaths_count_each_time(match: MatchState) -> None:
    match.entities["deaths"][RED_HERO] = 3
    assert score(match)["deaths"] == pytest.approx(3 * WEIGHTS[3])
    assert score(match, Team.RED)["deaths"] == pytest.approx(-3 * WEIGHTS[3])


@pytest.mark.parametrize(
    ("outcome", "blue", "red"),
    [(Outcome.BLUE_WIN, 1, -1), (Outcome.RED_WIN, -1, 1), (Outcome.DRAW, 0, 0)],
)
def test_the_result_is_worth_one(outcome: Outcome, blue: float, red: float) -> None:
    out, nothing = np.zeros(len(PARTS)), np.zeros(len(HINTS))
    for team, expected in ((Team.BLUE, blue), (Team.RED, red)):
        reward(nothing, nothing, outcome, team, DISCOUNT, out)
        assert out[0] == expected


def rewards_of_a_match(blue: Bot, red: Bot, seed: int) -> tuple[Outcome, np.ndarray]:
    """Shape: decision, team, part."""
    state = new_match(MatchConfig(), seed)
    commands, log = np.zeros(2, COMMAND), []
    before, after = np.zeros((2, len(HINTS))), np.zeros((2, len(HINTS)))
    while state.outcome is Outcome.ONGOING:
        for slot, bot in enumerate((blue, red)):
            bot(state.entities, state.rules, state.tick, slot, seed, commands[slot])
            standing(state.entities, state.rules, slot, before[slot])
        for _ in range(DECISION_TICKS):
            if state.outcome is Outcome.ONGOING:
                step(state, commands)
        parts = np.zeros((2, len(PARTS)))
        for team in Team:
            standing(state.entities, state.rules, team, after[team])
            reward(before[team], after[team], state.outcome, team, DISCOUNT, parts[team])
        log.append(parts)
    return state.outcome, np.array(log)


@pytest.mark.parametrize(("blue", "red"), [(pusher, random), (random, pusher), (hunter, random)])
def test_hints_cancel_out_over_a_match_and_leave_only_the_result(blue: Bot, red: Bot) -> None:
    outcome, parts = rewards_of_a_match(blue, red, seed=5)
    assert (parts.sum(axis=1) == 0.0).all()  # one team's reward is the other's loss
    assert np.abs(parts[:, :, 1:]).max() > 0.0

    discounts = DISCOUNT ** np.arange(len(parts))
    totals = (parts * discounts[:, None, None]).sum(axis=0)
    assert totals[:, 1:] == pytest.approx(0.0, abs=1e-12)
    result = {Outcome.BLUE_WIN: 1, Outcome.RED_WIN: -1, Outcome.DRAW: 0}[outcome]
    assert totals[0, 0] == pytest.approx(result * discounts[-1])


def earn(
    match: MatchState, *events: tuple[EventKind, int, int, float], losses: bool = False
) -> np.ndarray:
    """What each hero gets for these events, in points. Shape: hero, achievement."""
    earned = np.zeros((2 * match.config.heroes_per_team, len(ACHIEVEMENTS)))
    points(match.entities, np.array(list(events), EVENT), len(events), losses, earned)
    return earned / POINT


def pair_match() -> MatchState:
    """Heroes 0 and 2 are blue, 1 and 3 red, everybody far from everybody."""
    match = new_match(MatchConfig(heroes_per_team=2), 0)
    match.entities["x"][:4] = [-20.0, 0.0, 15.0, 25.0]
    return match


def test_points_pay_the_hero_who_did_it_and_the_whole_team_for_buildings() -> None:
    match = pair_match()
    units = match.entities
    tower, base = (
        int(np.flatnonzero((units["kind"] == kind) & (units["team"] == Team.RED))[0])
        for kind in (Kind.TOWER, Kind.BASE)
    )
    minion = len(units) - 1
    units["kind"][minion], units["team"][minion] = Kind.MINION, Team.RED
    tenth = float(units["max_hp"][1]) / 10.0
    for event, column, expected in (
        ((EventKind.DEATH, 0, minion, 0.0), "minions", [1.0, 0.0, 0.0, 0.0]),
        ((EventKind.DAMAGE, 0, 1, tenth), "hero_damage", [0.5, 0.0, 0.0, 0.0]),
        ((EventKind.DEATH, 0, 1, 0.0), "kills", [5.0, 0.0, 0.0, 0.0]),
        ((EventKind.DEATH, minion, tower, 0.0), "tower", [10.0, 0.0, 10.0, 0.0]),
        ((EventKind.DEATH, 0, base, 0.0), "base", [20.0, 0.0, 20.0, 0.0]),
    ):
        earned = earn(match, event)
        assert earned[:, ACHIEVEMENTS.index(column)] == pytest.approx(expected), column
        assert earned.sum() == pytest.approx(sum(expected)), column


class Pairs:
    """A match of pairs whose events are made up, with what `teamwork` pays for them."""

    def __init__(self) -> None:
        self.units = pair_match().entities
        self.minion = len(self.units) - 1
        self.units["kind"][self.minion], self.units["team"][self.minion] = Kind.MINION, Team.RED
        self.hurt, self.assists = np.full((len(self.units), 4), NEVER), np.zeros(4)
        self.share = 1.0

    def play(self, tick: int, *events: tuple[EventKind, int, int, float]) -> list[list[float]]:
        """What the heroes earn, and what they lose for themselves, in points."""
        earned, own = np.zeros((2, 4, len(ACHIEVEMENTS)))
        log = np.array(list(events), EVENT)
        seen = self.hurt, self.assists
        teamwork(self.units, log, len(log), tick, *seen, earned, own, self.share)
        return [(paid.sum(axis=1) / POINT).round(6).tolist() for paid in (earned, own)]


def test_only_teammates_who_hurt_the_victim_share_in_a_kill() -> None:
    team, kill = Pairs(), (EventKind.DEATH, 0, 1, 0.0)
    team.units["x"][2] = 3.0  # close to the victim, but it does nothing
    assert team.play(100, kill) == [[0.0] * 4, [0.0] * 4]
    team.play(200, (EventKind.DAMAGE, 2, 1, 50.0))
    assert team.play(200 + RECENT, kill)[0] == [2.0, 0.0, 2.0, 0.0]
    assert team.play(201 + RECENT, kill)[0] == [0.0] * 4
    team.play(500, (EventKind.DAMAGE, 2, 1, 50.0))
    assert team.play(501, (EventKind.DEATH, team.minion, 1, 0.0))[0] == [0.0, 0.0, 2.0, 0.0]
    assert team.assists.tolist() == [0.0, 0.0, 2.0, 0.0]
    team.share = 0.0  # a training without these rewards still counts
    team.play(600, (EventKind.DAMAGE, 2, 1, 50.0))
    assert team.play(601, kill)[0] == [0.0] * 4
    assert team.assists.tolist() == [0.0, 0.0, 3.0, 0.0]


def test_who_hurt_a_minion_gets_a_little_even_if_somebody_else_kills_it() -> None:
    team = Pairs()
    team.play(100, *((EventKind.DAMAGE, hero, team.minion, 50.0) for hero in (0, 2)))
    kill = (EventKind.DEATH, 0, team.minion, 0.0)
    assert team.play(101, kill)[0] == [0.0, 0.0, SHARE, 0.0]  # `points` pays the killer
    assert team.play(102, kill)[0] == [0.0] * 4  # that is the next minion already
    assert team.assists.tolist() == [0.0] * 4


def test_standing_by_while_a_teammate_is_killed_costs_points() -> None:
    team, kill = Pairs(), (EventKind.DEATH, 1, 0, 0.0)
    assert team.play(100, kill)[1] == [0.0] * 4  # the teammate is far away
    team.units["x"][2] = -15.0
    assert team.play(100, kill)[1] == [0.0, 0.0, -WATCHED, 0.0]
    team.play(200, (EventKind.DAMAGE, 2, 3, 50.0))
    assert team.play(210, kill)[1] == [0.0] * 4  # it fought, if against the other one
    assert team.play(400, (EventKind.DEATH, team.minion, 0, 0.0))[1] == [0.0] * 4
    team.units["hp"][2] = 0.0
    assert team.play(400, kill)[1] == [0.0] * 4


def test_nobody_is_paid_for_what_no_hero_did_or_for_creatures() -> None:
    match, minion = pair_match(), len(pair_match().entities) - 1
    match.entities["kind"][minion], match.entities["team"][minion] = Kind.CAMP, 2
    creature, by_minion = (EventKind.DEATH, 0, minion, 0.0), (EventKind.DEATH, minion, 1, 0.0)
    assert not earn(match, creature, by_minion, (EventKind.RESPAWN, -1, 1, 0.0)).any()


def test_with_stakes_own_deaths_and_lost_buildings_cost_as_much() -> None:
    match = pair_match()
    units, minion = match.entities, len(match.entities) - 1
    tower, base = (
        int(np.flatnonzero((units["kind"] == kind) & (units["team"] == Team.RED))[0])
        for kind in (Kind.TOWER, Kind.BASE)
    )
    units["kind"][minion], units["team"][minion] = Kind.MINION, Team.BLUE
    for event, expected in (
        ((EventKind.DEATH, 0, 1, 0.0), [5.0, -5.0, 0.0, 0.0]),
        ((EventKind.DEATH, minion, 1, 0.0), [0.0, -5.0, 0.0, 0.0]),  # also killed by a minion
        ((EventKind.DEATH, minion, tower, 0.0), [10.0, -10.0, 10.0, -10.0]),
        ((EventKind.DEATH, 0, base, 0.0), [20.0, -20.0, 20.0, -20.0]),
        ((EventKind.DEATH, 1, minion, 0.0), [0.0, 1.0, 0.0, 0.0]),  # lost minions cost nothing
    ):
        assert earn(match, event, losses=True).sum(axis=1).tolist() == pytest.approx(expected)


def test_in_a_contest_the_enemies_points_count_against_you() -> None:
    match = pair_match()
    earned = earn(match, (EventKind.DEATH, 0, 1, 0.0))
    compete(match.entities, earned)
    assert earned.sum(axis=1).tolist() == pytest.approx([5.0, -2.5, 0.0, -2.5])


@pytest.mark.parametrize("building", [RED_TOWER, RED_BASE])
def test_hitting_a_building_pays_more_than_its_fire_costs(lane: MatchState, building: int) -> None:
    units, earned = lane.entities, np.zeros((2, len(ACHIEVEMENTS)))
    second = [  # of a hero and a building that attack each other
        (EventKind.DAMAGE, BLUE_HERO, building, units["attack_damage"][BLUE_HERO]),
        (EventKind.DAMAGE, building, BLUE_HERO, units["attack_damage"][building]),
    ]
    pushing(units, np.array(second, EVENT), 2, earned)
    assert earned[BLUE_HERO].sum() > 0.0


def test_pushing_pays_for_tower_damage_and_costs_what_the_tower_does(lane: MatchState) -> None:
    units, minion = lane.entities, 6
    units["kind"][minion] = Kind.MINION
    for event, expected in (
        ((EventKind.DAMAGE, BLUE_HERO, RED_TOWER, 100.0), 2.0),  # a tenth of its hp
        ((EventKind.DAMAGE, RED_TOWER, BLUE_HERO, 120.0), -0.5),  # a fifth of the hero's
        ((EventKind.DAMAGE, RED_HERO, BLUE_HERO, 120.0), 0.0),
        ((EventKind.DEATH, RED_TOWER, BLUE_HERO, 0.0), -5.0),
        ((EventKind.DEATH, minion, BLUE_HERO, 0.0), -5.0),
        ((EventKind.DEATH, RED_HERO, BLUE_HERO, 0.0), 0.0),  # `compete` takes these 5
        ((EventKind.DAMAGE, BLUE_HERO, RED_BASE, 150.0), 2.0),
        ((EventKind.DAMAGE, RED_BASE, BLUE_HERO, 120.0), -0.5),
    ):
        earned = np.zeros((2, len(ACHIEVEMENTS)))
        pushing(units, np.array([event], EVENT), 1, earned)
        assert (earned.sum(axis=1) / POINT).tolist() == pytest.approx([expected, 0.0]), event


def test_a_slipstep_pays_only_when_the_lance_after_it_hits_a_hero(match: MatchState) -> None:
    def fight(*blue: Order) -> float:
        """Points for a few orders, held for half a second each, 6 units from the enemy."""
        fresh, earned = new_match(match.config, seed=0), np.zeros((2, len(ACHIEVEMENTS)))
        place(fresh, BLUE_HERO, -3.0, 0.0)
        place(fresh, RED_HERO, 3.0, 0.0)
        for one in blue:
            for events in play(fresh, 1, blue=one) + play(fresh, 9):
                following_up(fresh.entities, events, len(events), fresh.rules, earned)
        assert earned[RED_HERO].sum() == 0.0
        return float(earned[BLUE_HERO].sum() / POINT)

    dash, wait = slipstep(1, 0), [STAY] * 4
    assert fight(dash, lance(1, 0)) == pytest.approx(0.5)
    assert fight(lance(1, 0), dash, lance(1, 0)) == pytest.approx(0.5)
    assert fight(dash) == fight(lance(1, 0)) == fight(lance(1, 0), dash) == 0.0
    assert fight(dash, lance(-1, 0), STAY) == 0.0  # a miss
    assert fight(dash, *wait, lance(1, 0)) == 0.0  # too late to have anything to do with it


def test_healing_pays_only_at_home_and_while_hp_is_low(match: MatchState) -> None:
    hero, home = match.entities[BLUE_HERO], -match.config.hero_spawn_x
    for x, before, now, tenths in (
        (home, 60.0, 120.0, 1.0),
        (home, 210.0, 270.0, 0.5),  # low is less than 240 of 600
        (home, 300.0, 360.0, 0.0),
        (home, 120.0, 60.0, 0.0),
        (home, 0.0, 600.0, 0.0),  # it came back to life
        (0.0, 60.0, 120.0, 0.0),
    ):
        place(match, BLUE_HERO, x, 0.0)
        hero["hp"] = now
        assert recovery(hero, before, match.rules) / POINT == pytest.approx(0.2 * tenths)


def test_wise_minions_at_the_tower_cost_what_hurting_them_wins_back() -> None:
    match = pair_match()
    units, minion = match.entities, len(match.entities) - 1
    units["kind"][minion], units["team"][minion] = Kind.MINION, Team.RED
    units["hp"][minion] = units["max_hp"][minion] = 300.0
    debts = np.zeros(len(units))

    def play(x: float, hp: float, *events: tuple[EventKind, int, int, float]) -> list[float]:
        own, log = np.zeros((4, len(ACHIEVEMENTS))), np.array(list(events), EVENT)
        units["x"][minion], units["hp"][minion] = x, hp
        defending(units, log, len(log), debts, own)
        return (own.sum(axis=1) / POINT / INVADER).round(6).tolist()

    assert play(0.0, 300.0) == [0.0] * 4  # in the middle
    assert play(-10.0, 300.0) == [-0.5, 0.0, -0.5, 0.0]  # at the tower of blue
    assert play(-10.0, 300.0) == [0.0] * 4  # once is enough
    assert play(-10.0, 150.0, (EventKind.DAMAGE, 2, minion, 150.0)) == [0.0, 0.0, 0.5, 0.0]
    assert play(-10.0, 0.0, (EventKind.DAMAGE, 0, minion, 999.0)) == [0.5, 0.0, 0.0, 0.0]
    assert play(-10.0, 300.0) == [-0.5, 0.0, -0.5, 0.0]  # the next one
    assert play(0.0, 300.0) == [0.5, 0.0, 0.5, 0.0]  # it went away again


def test_wise_odds_of_two_against_one() -> None:
    team, log = Pairs(), np.array([(EventKind.DEATH, 0, 1, 0.0)], EVENT)
    team.hurt[1, [0, 2]] = 99

    def play() -> list[list[float]]:
        earned, own = np.zeros((2, 4, len(ACHIEVEMENTS)))
        outnumbering(team.units, log, 1, 100, team.hurt, earned, own)
        return [(paid.sum(axis=1) / POINT).round(6).tolist() for paid in (earned, own)]

    team.units["x"][:4] = [0.0, 1.0, 2.0, 25.0]
    assert play() == [[UPPER_HAND, 0.0, UPPER_HAND, 0.0], [0.0, -OUTNUMBERED, 0.0, 0.0]]
    team.units["x"][3] = 3.0  # two against two
    assert play() == [[0.0] * 4, [0.0] * 4]


def test_wise_weak_heroes_waste_and_refills() -> None:
    match = pair_match()
    units, rules = match.entities, match.rules
    hit = np.array([(EventKind.DAMAGE, 0, 1, 60.0)], EVENT)
    paid = []
    for hp in (500.0, 200.0, 50.0):  # after the blow
        units["hp"][1], earned = hp, np.zeros((4, len(ACHIEVEMENTS)))
        points(units, hit, 1, False, earned, 5.0, WEAK)
        paid.append(earned[0, 2] / POINT)
    assert paid == pytest.approx([0.5, 0.75, 1.0])

    def lost(action: Action, *more: tuple[EventKind, int, int, float]) -> float:
        own = np.zeros((4, len(ACHIEVEMENTS)))
        log = np.array([(EventKind.CAST, 0, -1, float(action)), *more], EVENT)
        thrift(units, log, len(log), rules, own)
        return float(-own[0].sum() / POINT)

    units["ultimate_x"][0], units["ultimate_y"][0] = units["x"][1], units["y"][1]
    assert lost(Action.ULTIMATE) == pytest.approx(MANA / 3)
    units["ultimate_x"][0] -= 10.0
    assert lost(Action.ULTIMATE) == pytest.approx(MANA / 3 + EMPTY)
    assert lost(Action.RECALL) == 0.0
    full = units["max_hp"][2] * rules["wellspring_share"]
    unneeded = lost(Action.AREA_HEAL)
    assert unneeded - lost(Action.AREA_HEAL, (EventKind.HEAL, 0, 2, full)) == pytest.approx(WASTED)

    hero = units[0]
    hero["x"], hero["hp"], hero["mana"] = -rules["hero_spawn_x"], 600.0, 300.0
    assert refill(hero, 60.0, 150.0, rules) / POINT == pytest.approx((1 - LOW) * REFILL + MANA / 2)
    hero["x"] = 0.0
    assert refill(hero, 60.0, 150.0, rules) == 0.0
