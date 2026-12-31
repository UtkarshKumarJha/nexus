import pytest

from simulation import EventKind, MatchState
from tests.helpers import BLUE_HERO, RED_HERO, attack, lance, place, play


def test_a_death_nearby_gives_experience_even_without_the_last_hit(lane: MatchState) -> None:
    """Two minions, one of each team, kill each other near blue and far from red."""
    config, units = lane.config, lane.entities
    play(lane, 1)  # the first wave: slots 6 and 7 are the innermost melee minions
    units["hp"][8:] = 0.0
    for distance, earned in ((9.8, config.melee.bounty), (10.2, 0.0)):
        units["experience"][:2] = 0.0
        place(lane, BLUE_HERO, 0.0, 0.0)
        place(lane, RED_HERO, 8.0, 7.0)
        for slot in (6, 7):
            place(lane, slot, -distance - config.hero.radius - config.melee.radius, 0.5 - slot % 2)
            units["hp"][slot], units["attack_ready"][slot] = 1.0, 0
        play(lane, 1)
        assert (units["hp"][[6, 7]] == 0.0).all()
        assert units["experience"][:2].tolist() == [earned, 0.0]


def test_a_level_makes_a_hero_stronger_and_its_death_longer(match: MatchState) -> None:
    config, units = match.config, match.entities
    place(match, BLUE_HERO, -2.0, 0.0)
    place(match, RED_HERO, 2.0, 0.0)
    units["hp"][RED_HERO] = 1.0
    units["hp"][BLUE_HERO] = 300.0
    log = play(match, 1, blue=attack(RED_HERO))[0]
    assert [EventKind(int(kind)) for kind in log["kind"]] == [
        EventKind.DAMAGE,
        EventKind.DEATH,
        EventKind.LEVEL_UP,
        EventKind.GOLD,
    ]
    assert (log["target"][2], log["amount"][2]) == (BLUE_HERO, 2.0)
    hero = units[BLUE_HERO]
    assert (hero["level"], hero["experience"]) == (2, config.hero.bounty)
    assert hero["max_hp"] == config.hero.max_hp + config.hp_per_level
    assert hero["hp"] == 300.0 + config.hp_per_level
    assert hero["attack_damage"] == config.hero.attack_damage + config.damage_per_level
    assert units["respawn_at"][RED_HERO] == 0 + round(config.respawn_time * 20)

    place(match, RED_HERO, 2.0, 0.0)
    units["hp"][RED_HERO] = 600.0
    play(match, 5)
    play(match, 10, blue=lance(1, 0))
    assert units["hp"][RED_HERO] == 600.0 - config.lance_damage - config.ability_per_level

    units["hp"][BLUE_HERO] = 1.0
    tick = match.tick
    play(match, 1, red=attack(BLUE_HERO))
    longer = config.respawn_time + config.respawn_per_level
    assert units["respawn_at"][BLUE_HERO] == tick + round(longer * 20)


def test_levels_cost_more_each_time_and_stop_at_the_highest(match: MatchState) -> None:
    units, config = match.entities, match.config
    reached = []
    for steps in (0.99, 1.0, 2.99, 3.0, 6.0, 15.0, 99.0):
        units["experience"][BLUE_HERO] = steps * config.level_experience
        play(match, 1)
        reached.append(int(units["level"][BLUE_HERO]))
    assert reached == [1, 2, 2, 3, 4, 6, 10]
    assert units["max_hp"][BLUE_HERO] == pytest.approx(config.hero.max_hp + 9 * config.hp_per_level)
    assert units["level"][RED_HERO] == 1
