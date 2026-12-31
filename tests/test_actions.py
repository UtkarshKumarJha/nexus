"""Masks are checked against the game itself, in thousands of situations from real matches."""

from collections import Counter
from collections.abc import Iterator
from itertools import chain

import numpy as np
import pytest

from agents.scripted import pusher, random
from environment.actions import MOVES, find_masks, give_order, read_order, takes_target
from environment.observation import find_rows
from simulation import (
    COMMAND,
    DECISION_TICKS,
    Action,
    EventKind,
    Kind,
    MatchConfig,
    MatchState,
    Outcome,
    new_match,
    step,
)
from simulation.abilities import heals
from simulation.combat import can_attack, gap
from simulation.config import HEROES
from simulation.contracts import Item
from simulation.vision import visible
from tests.helpers import BLUE_HERO, RED_HERO, Records, place, play

ROWS = 8


def choices(state: MatchState, slot: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    enemies = np.zeros(ROWS, np.int64)
    find_rows(state.entities, visible(state.entities, state.rules, slot), slot, 1 - slot, enemies)
    moves, actions = np.zeros(len(MOVES), np.bool_), np.zeros(len(Action), np.bool_)
    targets = np.zeros((len(Action), ROWS), np.bool_)
    find_masks(state.entities, state.rules, state.tick, slot, enemies, moves, actions, targets)
    return enemies, moves, actions, targets


def after(
    state: MatchState, slot: int, enemies: np.ndarray, choice: tuple[int, int, int], ticks: int
) -> tuple[MatchState, list[Records]]:
    """What would happen if this hero chose this, and the other one stood still."""
    copy = MatchState(
        state.config,
        state.rules,
        state.entities.copy(),
        state.projectiles.copy(),
        state.wave,
        state.events,
        state.tick,
        state.outcome,
    )
    commands = np.zeros(2, COMMAND)
    give_order(copy.entities, slot, enemies, *choice, commands[slot])
    log = []
    for _ in range(ticks):
        if copy.outcome is Outcome.ONGOING:
            step(copy, commands)
            log.append(copy.events)
    return copy, log


def situations(seed: int, hero: str = "kestrel") -> Iterator[MatchState]:
    """Every decision moment of a match between a pusher and a random bot."""
    state = new_match(MatchConfig(roster=(hero,), ultimate_level=1), seed)
    commands = np.zeros(2, COMMAND)
    while state.outcome is Outcome.ONGOING:
        if state.tick % DECISION_TICKS == 0:
            yield state
            for slot, bot in enumerate((pusher, random)):
                bot(state.entities, state.rules, state.tick, slot, seed, commands[slot])
        step(state, commands)


def near_soon(state: MatchState, slot: int) -> bool:
    units, me = state.entities, state.entities[slot]
    others = [u for u in units if u["team"] != me["team"] and u["hp"] > 0.0 and u["move_speed"]]
    return any(gap(me, unit) <= state.rules["quake_radius"] + 0.5 for unit in others)


@pytest.mark.parametrize("name", HEROES)
def test_what_a_mask_forbids_would_have_done_nothing(name: str) -> None:
    checked = 0
    for i, state in enumerate(situations(seed=1, hero=name)):
        slot, move = i % 2, i % 9
        enemies, _, actions, targets = choices(state, slot)
        if state.entities["recall_at"][slot]:
            continue  # it has to see that through: see test_recall.py
        for action in Action:
            aimed = takes_target(HEROES[name], action)
            still = action == Action.RECALL
            plain, _ = after(state, slot, enemies, (0 if still else move, Action.NONE, 0), 1)
            for row in range(ROWS if aimed else 1):
                if actions[action] and (targets[action, row] or not aimed):
                    continue
                forbidden, first = after(state, slot, enemies, (move, action, row), 1)
                mine = first[0][first[0]["source"] == slot]
                if (mine["kind"] == EventKind.CAST).any():
                    # At someone out of range: the rules allow it, but it cannot reach.
                    # A Quake without anyone near: the same, unless somebody comes just now.
                    if not aimed and near_soon(state, slot):
                        continue
                    _, log = after(state, slot, enemies, (0, action, row), DECISION_TICKS)
                    events = np.concatenate(log)
                    hits = (events["kind"] == EventKind.DAMAGE) & (events["source"] == slot)
                    assert not (hits & ((events["target"] == enemies[row]) | (not aimed))).any()
                    continue
                me = plain.entities[slot]
                walked_into_reach = (
                    action == Action.ATTACK
                    and enemies[row] >= 0
                    and gap(me, plain.entities[enemies[row]]) <= me["attack_range"]
                )
                if not walked_into_reach:
                    assert (forbidden.entities == plain.entities).all(), (state.tick, action, row)
                    checked += 1
    assert checked > 9_000


@pytest.mark.parametrize("name", HEROES)
def test_what_a_mask_allows_really_happens(name: str) -> None:
    seen = dict.fromkeys((action for action in Action if action != Action.NONE), 0)
    for i, state in enumerate(situations(seed=2, hero=name)):
        slot = i % 2
        enemies, moves, actions, targets = choices(state, slot)
        for action in seen:
            if not actions[action]:
                continue
            row = int(np.flatnonzero(targets[action])[0])
            move = 1 if action == Action.ABILITY_2 else 0
            assert moves[move]
            result, log = after(state, slot, enemies, (move, action, row), DECISION_TICKS)
            events = np.concatenate(log)
            mine = events[events["source"] == slot]
            if action == Action.ATTACK:
                happened = (
                    (mine["kind"] == EventKind.DAMAGE) & (mine["target"] == enemies[row])
                ).any()
                excused = not can_attack(result.entities, slot, enemies[row])  # it died or left
            elif action == Action.BUY:
                happened = ((mine["kind"] == EventKind.BUY) & (mine["amount"] == row)).any()
                excused = state.entities["dash_until"][slot] > state.tick  # out of its home
            else:
                happened = ((mine["kind"] == EventKind.CAST) & (mine["amount"] == action)).any()
                excused = action in (Action.SELF_HEAL, Action.AREA_HEAL) and not heals(
                    result.entities, state.rules, slot, action
                )  # the fountain was faster, or the wounded minion died
            assert happened or excused or result.entities["hp"][slot] == 0.0, (state.tick, action)
            seen[action] += bool(happened)
    assert min(seen.values()) > 5, seen


def test_a_bots_order_comes_back_as_the_closest_possible_decision() -> None:
    wanted, given = np.zeros(2, COMMAND)
    seen: Counter[int] = Counter()
    for state in chain(situations(seed=8), situations(seed=14)):  # recalls are rare
        for slot in (BLUE_HERO, RED_HERO):
            enemies, moves, actions, targets = choices(state, slot)
            pusher(state.entities, state.rules, state.tick, slot, 6, wanted)
            decision = np.zeros(3, np.int64)
            read_order(state.entities, slot, enemies, actions, targets, wanted, decision)
            move, action, target = decision.tolist()
            assert moves[move] and actions[action] and targets[action, target]
            give_order(state.entities, slot, enemies, move, action, target, given)
            if state.entities["hp"][slot] <= 0.0:
                continue
            seen[action] += 1
            assert given["action"] == (wanted["action"] if actions[wanted["action"]] else 0)
            if action == Action.ATTACK:
                assert given["target"] == wanted["target"]
            length = np.hypot(wanted["move_x"], wanted["move_y"])
            stunned = moves.sum() == 1
            if length > 0.5 and not stunned:  # at most half the angle between two directions away
                dot = wanted["move_x"] * given["move_x"] + wanted["move_y"] * given["move_y"]
                assert dot / length > np.cos(np.pi / 8) - 1e-9
    assert min(seen[action] for action in Action) > 0, seen


def test_the_dead_can_only_wait_and_shop(match: MatchState) -> None:
    match.entities["hp"][BLUE_HERO] = 0.0
    _, _, actions, targets = choices(match, BLUE_HERO)
    assert np.flatnonzero(actions).tolist() == [Action.NONE, Action.BUY]
    assert np.flatnonzero(targets[Action.BUY]).tolist() == [Item.BOOTS]  # there is gold for these
    match.entities["gold"][BLUE_HERO] = 0.0
    _, moves, actions, targets = choices(match, BLUE_HERO)
    assert np.flatnonzero(moves).tolist() == [0]
    assert np.flatnonzero(actions).tolist() == [Action.NONE]
    assert targets.any(axis=1).all()  # every row can be sampled from


@pytest.mark.parametrize("slot", [BLUE_HERO, RED_HERO])
def test_forward_is_towards_the_enemy_for_both_teams(match: MatchState, slot: int) -> None:
    place(match, BLUE_HERO, -5.0, 0.0)
    place(match, RED_HERO, 5.0, 0.0)
    enemies, *_ = choices(match, slot)
    later, _ = after(match, slot, enemies, (1, Action.NONE, 0), 20)
    assert abs(later.entities["x"][slot]) == pytest.approx(1.5)
    dashed, _ = after(match, slot, enemies, (5, Action.ABILITY_2, 0), 1)
    assert abs(dashed.entities["dash_x"][slot]) == pytest.approx(3.5 / 4)
    assert np.sign(dashed.entities["dash_x"][slot]) == (-1 if slot == BLUE_HERO else 1)


def test_rows_point_at_the_units_seen_in_the_observation(lane: MatchState) -> None:
    play(lane, 1)
    enemies, *_ = choices(lane, BLUE_HERO)
    kinds = lane.entities["kind"][enemies[enemies >= 0]].tolist()
    assert kinds == [Kind.HERO] + [Kind.MINION] * 4 + [Kind.TOWER, Kind.BASE]
