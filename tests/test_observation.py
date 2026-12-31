import numpy as np
import pytest

from agents.scripted import pusher, random
from environment.observation import LIMIT, feature_names, observation
from simulation import (
    COMMAND,
    DECISION_TICKS,
    Action,
    MatchConfig,
    MatchState,
    Outcome,
    new_match,
    step,
)
from tests.helpers import (
    BLUE_HERO,
    RED_HERO,
    RED_TOWER,
    attack,
    lance,
    order,
    place,
    play,
)


def seen(state: MatchState, slot: int = BLUE_HERO) -> dict[str, float]:
    values = observation(state.entities, state.projectiles, state.rules, state.tick, slot)
    names = feature_names(state.entities, slot)
    assert len(names) == len(values) == len(set(names))
    return dict(zip(names, values.tolist(), strict=True))


def test_a_hero_sees_itself_and_the_clock(match: MatchState) -> None:
    config = match.config
    place(match, BLUE_HERO, -6.0, 4.0)
    play(match, 100, blue=order(move=(0, -0.2)))
    view = seen(match)
    assert view["time_left"] == pytest.approx(1 - 5 / config.time_limit)
    assert view["next_wave"] == pytest.approx(25 / 30)
    assert view["self.x"] == pytest.approx(-6.0 / config.half_length)
    assert view["self.y"] == pytest.approx((4.0 - 0.7 * 5) / config.half_width)
    assert (view["self.vx"], view["self.vy"]) == pytest.approx((0.0, -0.07))
    assert (view["self.hp"], view["self.mana"], view["self.alive"]) == (1.0, 1.0, 1.0)
    assert (view["own_base_exposed"], view["enemy_base_exposed"]) == (0.0, 0.0)


def test_waiting_times_count_down_to_zero(match: MatchState) -> None:
    place(match, BLUE_HERO, -2.0, 0.0)
    place(match, RED_HERO, 2.0, 0.0)
    play(match, 1, blue=attack(RED_HERO))
    view = seen(match)
    assert view["self.attack_wait"] == pytest.approx(19 / 20)
    assert view["self.lock_left"] == pytest.approx(5 / 6)
    play(match, 1, blue=lance(1, 0))
    assert seen(match)["self.lance_wait"] == pytest.approx(119 / 120)
    play(match, 120)
    view = seen(match)
    assert view["self.attack_wait"] == view["self.lock_left"] == view["self.lance_wait"] == 0.0


def test_enemies_are_described_by_where_they_are_from_here(match: MatchState) -> None:
    place(match, BLUE_HERO, 0.0, 0.0)
    place(match, RED_HERO, 3.0, -4.0)
    match.entities["hp"][RED_HERO] = 150.0
    view = seen(match)
    assert view["enemy.hero_0.present"] == 1.0
    assert view["enemy.hero_0.hp"] == 0.25
    assert view["enemy.hero_0.dx"] == pytest.approx(3 / 15)
    assert view["enemy.hero_0.dy"] == pytest.approx(-4 / 15)
    assert view["enemy.hero_0.gap"] == pytest.approx(4 / 15)
    assert view["enemy.hero_0.in_reach"] == 1.0
    assert view["enemy.tower_0.in_reach"] == 0.0
    assert view["enemy.base_0.dx"] == pytest.approx(25 / 15)
    assert view["ally.tower_0.dx"] == pytest.approx(-1.0)

    match.entities["hp"][RED_HERO] = 0.0
    match.entities["respawn_at"][RED_HERO] = 1000
    view = seen(match)
    known = {name for name, value in view.items() if value and name.startswith("enemy.hero_0")}
    assert known == {"enemy.hero_0.kestrel", "enemy.hero_0.level"}  # as on the scoreboard
    dead = seen(match, RED_HERO)
    assert (dead["self.alive"], dead["self.respawn_left"]) == (0.0, 1.0)


def test_a_flying_lance_is_seen_by_the_enemy_only(match: MatchState) -> None:
    place(match, BLUE_HERO, 0.0, 0.0)
    place(match, RED_HERO, 6.0, 3.0)
    play(match, 1, blue=lance(0, 1))
    view = seen(match, RED_HERO)
    assert view["enemy.hero_0.lance"] == 1.0
    assert view["enemy.hero_0.lance_dx"] == pytest.approx(6 / 15)
    assert view["enemy.hero_0.lance_dy"] == pytest.approx((3 - 0.7) / 15)
    assert (view["enemy.hero_0.lance_aim_x"], view["enemy.hero_0.lance_aim_y"]) == (0.0, -1.0)
    assert seen(match)["enemy.hero_0.lance"] == 0.0


def test_danger_under_a_tower_is_visible(match: MatchState) -> None:
    place(match, BLUE_HERO, 9.0, 0.0)
    assert (seen(match)["self.in_tower_reach"], seen(match)["self.targeted_by_tower"]) == (1.0, 0.0)
    play(match, 1)
    assert seen(match)["self.targeted_by_tower"] == 1.0
    match.entities["hp"][RED_TOWER] = 0.0
    view = seen(match)
    assert (view["self.in_tower_reach"], view["enemy_base_exposed"]) == (0.0, 1.0)


def test_the_five_nearest_minions_are_listed_nearest_first(lane: MatchState) -> None:
    play(lane, 1)
    red = np.flatnonzero((lane.entities["kind"] == 3) & (lane.entities["team"] == 1))[:7]
    lane.entities["hp"][red] = 100.0
    lane.entities["max_hp"][red] = 100.0
    lane.entities["radius"][red] = 0.4
    place(lane, BLUE_HERO, 0.0, 0.0)
    for distance, slot in zip((7, 3, 9, 5, 4, 8, 6), red, strict=True):
        place(lane, slot, float(distance), 0.0)
    view = seen(lane)
    listed = [view[f"enemy.minion_{i}.dx"] * 15 for i in range(5)]
    assert listed == pytest.approx([3, 4, 5, 6, 7])


@pytest.mark.parametrize("bot", [pusher, random])
def test_both_teams_see_the_same_in_a_mirrored_match_and_values_stay_bounded(bot: object) -> None:
    state = new_match(MatchConfig(), seed=1)
    commands = np.zeros(2, COMMAND)
    while state.outcome is Outcome.ONGOING:
        if state.tick % DECISION_TICKS == 0:
            views = [
                observation(state.entities, state.projectiles, state.rules, state.tick, slot)
                for slot in range(2)
            ]
            assert (views[0] == views[1]).all()
            assert (np.abs(views[0]) <= LIMIT).all()
            bot(state.entities, state.rules, state.tick, 0, 1, commands[0])  # type: ignore[operator]
            commands[1] = commands[0]
            for name in ("move_x", "move_y", "aim_x", "aim_y"):
                commands[name][1] = -commands[name][0]
            if commands["target"][0] >= 0 and commands["action"][0] != Action.BUY:
                commands["target"][1] = commands["target"][0] ^ 1
        step(state, commands)
