"""Every tunable number in the simulation. Distances are world units, times are seconds."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field, fields

import numpy as np

from simulation.contracts import Hero, Team

TICKS_PER_SECOND = 20
DT = 1.0 / TICKS_PER_SECOND
DECISION_TICKS = 4  # bots and policies decide this often, and their order is held in between


def to_ticks(seconds: float) -> int:
    """Convert a duration to ticks, refusing durations the fixed timestep cannot represent."""
    ticks = round(seconds * TICKS_PER_SECOND)
    if not math.isclose(ticks, seconds * TICKS_PER_SECOND, abs_tol=1e-9):
        raise ValueError(f"{seconds} s is not a whole number of {DT} s ticks")
    return ticks


def _require_sensible_numbers(config: object, fields_: tuple[str, ...]) -> None:
    for name in fields_:
        value = getattr(config, name)
        if not (math.isfinite(value) and value >= 0.0):
            raise ValueError(f"{name} must be finite and not negative, got {value}")


@dataclass(frozen=True, slots=True)
class UnitStats:
    """Starting statistics of one kind of unit."""

    max_hp: float
    radius: float
    move_speed: float = 0.0
    max_mana: float = 0.0
    attack_damage: float = 0.0
    attack_range: float = 0.0  # between the edges of the two bodies
    attack_period: float = 1.0
    bounty: float = 0.0  # experience for the heroes who are near when it dies
    gold: float = 0.0  # for the hero who kills it, or for the whole team: see `items.py`

    def __post_init__(self) -> None:
        _require_sensible_numbers(self, tuple(f.name for f in fields(self)))
        if self.max_hp == 0.0 or self.radius == 0.0:
            raise ValueError("max_hp and radius must be positive")
        if to_ticks(self.attack_period) < 1:
            raise ValueError("attack_period must be at least one tick")


HEROES = {"kestrel": Hero.KESTREL, "bastion": Hero.BASTION, "willow": Hero.WILLOW}


@dataclass(frozen=True, slots=True)
class MatchConfig:
    """A lane along the x axis, centred on the origin. Blue holds negative x, red positive.

    Positions are given for red. Blue's are their exact negation, which is what makes the two
    sides provably equal (docs/DECISIONS.md D-004).
    """

    heroes_per_team: int = 1
    roster: tuple[str, ...] = ("kestrel",)  # who plays in each team, over and over
    red_roster: tuple[str, ...] = ()  # if red has others, for measuring how strong heroes are
    passives: int = 1  # 0 takes each hero its passive ability
    jungle: int = 0  # 1 puts creatures between the lanes; needs 3 lanes
    lanes: int = 1  # or 3, which needs a map as wide as `three_lanes` makes it
    lane_gap: float = 14.0  # between the middles of neighbouring lanes

    half_length: float = 33.0
    half_width: float = 8.0
    river: float = 1.7  # half its width; heroes cannot walk through it
    bridge: float = 4.0  # half the width of a lane, where it crosses the river
    base_x: float = 25.0
    hero_spawn_x: float = 29.5  # behind the base
    tower_x: float = 15.0
    spawn_jitter: float = 1.0
    time_limit: float = 480.0

    respawn_time: float = 20.0
    respawn_per_level: float = 2.0  # longer for every level after the first
    attack_lock: float = 0.25  # a hero stands still this long after an attack
    mana_regen: float = 4.0  # per second
    fountain_radius: float = 3.0  # around the hero spawn
    fountain_rate: float = 0.3  # share of maximum hp and mana per second

    max_level: int = 10
    level_experience: float = 75.0  # the first level costs this much, each later one this much more
    experience_range: float = 10.0
    hp_per_level: float = 50.0
    damage_per_level: float = 5.0
    ability_per_level: float = 12.0  # more damage or healing

    mastery_level: int = 6  # from here on an ultimate has its full strength
    mastery_power: float = 0.25  # more damage or healing
    mastery_haste: float = 0.75  # share of its cooldown that is left
    fracture_time: float = 3.0
    fracture_damage: float = 40.0
    fracture_per_level: float = 5.0

    start_gold: float = 300.0
    gold_per_second: float = 2.0
    gold_share: float = 0.4  # of what a kill pays, for teammates close by
    item_slots: int = 4
    windsteel_cost: float = 500.0
    windsteel_damage: float = 26.0
    quickstring_cost: float = 500.0
    quickstring_speed: float = 0.25  # more attacks
    farsight_cost: float = 450.0
    farsight_range: float = 0.25  # further
    boots_cost: float = 300.0
    boots_speed: float = 0.6
    plate_cost: float = 500.0
    plate_cut: float = 0.18  # less damage
    bloodroot_cost: float = 450.0
    bloodroot_hp: float = 150.0
    bloodroot_drink: float = 0.1  # of the damage to units
    splinter_cost: float = 500.0
    splinter_power: float = 0.25
    splinter_haste: float = 0.2  # shorter cooldowns
    breaker_cost: float = 450.0
    breaker_bonus: float = 0.6  # more damage to towers and bases

    lance_damage: float = 130.0
    lance_speed: float = 14.0
    lance_range: float = 8.0
    lance_radius: float = 0.3
    lance_mana: float = 50.0
    lance_cooldown: float = 6.0
    slipstep_distance: float = 3.5
    slipstep_time: float = 0.2
    slipstep_mana: float = 40.0
    slipstep_cooldown: float = 5.0
    quake_damage: float = 90.0
    quake_radius: float = 3.0
    quake_stun: float = 0.75
    quake_mana: float = 60.0
    quake_cooldown: float = 8.0
    bulwark_shield: float = 180.0
    bulwark_time: float = 3.0
    bulwark_reach: float = 4.0  # for teammates, who get this share of the shield:
    bulwark_share: float = 0.6
    bulwark_mana: float = 50.0
    bulwark_cooldown: float = 12.0
    snare_damage: float = 85.0
    snare_speed: float = 12.0
    snare_range: float = 8.0
    snare_radius: float = 0.35
    snare_root: float = 1.25
    snare_mana: float = 50.0
    snare_cooldown: float = 8.0
    mend_amount: float = 130.0
    mend_range: float = 7.0
    mend_mana: float = 70.0
    mend_cooldown: float = 8.0

    ultimate_level: int = 3
    ultimate_pulse: float = 0.5  # between two effects of one that lasts
    lancefall_damage: float = 320.0  # for someone who stays in it from beginning to end
    lancefall_range: float = 8.0
    lancefall_radius: float = 2.5
    lancefall_time: float = 2.0
    lancefall_mana: float = 100.0
    lancefall_cooldown: float = 40.0
    avalanche_damage: float = 180.0
    avalanche_range: float = 7.0
    avalanche_radius: float = 3.0
    avalanche_stun: float = 1.0
    avalanche_time: float = 0.6  # in the air
    avalanche_mana: float = 100.0
    avalanche_cooldown: float = 45.0
    wildbloom_damage: float = 80.0
    wildbloom_root: float = 1.25
    wildbloom_radius: float = 4.0
    wildbloom_time: float = 4.0
    wildbloom_amount: float = 320.0  # healing for someone who stays in it
    wildbloom_mana: float = 120.0
    wildbloom_cooldown: float = 45.0

    renew_share: float = 0.25  # of a hero's own hp
    renew_mana: float = 60.0
    renew_cooldown: float = 30.0
    wellspring_share: float = 0.15  # of the hp of every hero and minion of the team
    wellspring_radius: float = 5.0
    wellspring_mana: float = 80.0
    wellspring_cooldown: float = 45.0
    recall_time: float = 3.0
    keen_eye_below: float = 0.4  # share of the target's hp
    keen_eye_bonus: float = 0.25
    old_stone_below: float = 0.4
    old_stone_cut: float = 0.25
    breath_radius: float = 6.0
    breath_rate: float = 0.01  # share of hp per second

    hero: UnitStats = field(
        default=UnitStats(
            max_hp=600.0,
            radius=0.5,
            move_speed=3.5,
            max_mana=300.0,
            attack_damage=50.0,
            attack_range=5.0,
            attack_period=1.0,
            bounty=100.0,
            gold=150.0,
        )
    )
    bastion: UnitStats = field(
        default=UnitStats(
            max_hp=850.0,
            radius=0.6,
            move_speed=3.4,
            max_mana=250.0,
            attack_damage=72.0,
            attack_range=1.3,
            attack_period=1.0,
            bounty=100.0,
            gold=150.0,
        )
    )
    willow: UnitStats = field(
        default=UnitStats(
            max_hp=620.0,
            radius=0.5,
            move_speed=3.5,
            max_mana=350.0,
            attack_damage=50.0,
            attack_range=5.5,
            attack_period=1.0,
            bounty=100.0,
            gold=150.0,
        )
    )
    # Towers and bases have this many hp for each hero in a team. Both shoot, and reach further than
    # any hero: whoever attacks one without minions in front is shot.
    tower: UnitStats = field(
        default=UnitStats(
            max_hp=1000.0,
            radius=1.0,
            attack_damage=120.0,
            attack_range=8.5,
            attack_period=1.0,
            gold=150.0,
        )
    )
    base: UnitStats = field(
        default=UnitStats(
            max_hp=1500.0, radius=1.5, attack_damage=120.0, attack_range=8.5, attack_period=2.0
        )
    )

    wave_interval: float = 30.0
    wave_x: float = 22.0
    wave_lane: float = 1.6  # how far minions step aside to pass a tower
    minion_sight: float = 6.0
    siege_from: float = 180.0  # from here on, buildings take more damage with every wave
    siege_growth: float = 0.25
    wave_growth: float = 0.08  # of the hp and damage of minions, more in every wave
    champion_hp: float = 3.0  # times as much, once the enemy's tower in its lane has fallen
    champion_damage: float = 3.0
    waves_at_once: int = 3  # room for this many full waves per team
    melee_per_wave: int = 3
    ranged_per_wave: int = 1
    melee: UnitStats = field(
        default=UnitStats(
            max_hp=300.0,
            radius=0.4,
            move_speed=3.0,
            attack_damage=12.0,
            attack_range=0.4,
            bounty=30.0,
            gold=20.0,
        )
    )
    ranged: UnitStats = field(
        default=UnitStats(
            max_hp=200.0,
            radius=0.4,
            move_speed=3.0,
            attack_damage=20.0,
            attack_range=4.0,
            bounty=40.0,
            gold=25.0,
        )
    )

    camp: UnitStats = field(
        default=UnitStats(
            max_hp=700.0,
            radius=0.6,
            move_speed=3.0,
            attack_damage=35.0,
            attack_range=0.5,
            bounty=80.0,
            gold=60.0,
        )
    )
    warden: UnitStats = field(
        default=UnitStats(
            max_hp=2500.0,
            radius=1.0,
            move_speed=3.0,
            attack_damage=90.0,
            attack_range=1.0,
            bounty=200.0,
            gold=100.0,
        )
    )
    camp_x: float = 11.0  # the Wardens live in the river; everyone halfway between two lanes
    camp_respawn: float = 60.0
    warden_first: float = 120.0  # when the Wardens appear
    warden_respawn: float = 120.0
    fog: int = 0  # 1 hides what is far from every unit of a team
    hero_sight: float = 12.0
    wave_sight: float = 9.0  # of a minion
    building_sight: float = 12.0

    leash: float = 6.0  # a creature chased further than this from home gives up
    blessing: float = 0.25  # extra damage for a team that defeated a Warden
    blessing_time: float = 60.0

    def __post_init__(self) -> None:
        _require_sensible_numbers(self, RULES.names or ())
        for name in DURATIONS:
            to_ticks(getattr(self, name))
        if self.time_limit == 0.0:
            raise ValueError("time_limit must be at least one tick")
        if self.max_level < 1 or self.level_experience == 0.0:
            raise ValueError("max_level and level_experience must be positive")
        soonest = 1.0 - self.splinter_haste
        if self.lance_range > self.lance_speed * self.lance_cooldown * soonest:
            raise ValueError("a Lance must land before the next one is ready")
        if self.snare_range > self.snare_speed * self.snare_cooldown * soonest:
            raise ValueError("a Snare must land before the next one is ready")
        if self.item_slots < 0 or not (self.splinter_haste < 1.0 and self.plate_cut <= 1.0):
            raise ValueError("items need slots, and shares below 1")
        for name in ("slipstep_time", "avalanche_time", "ultimate_pulse", "recall_time"):
            if to_ticks(getattr(self, name)) < 1:
                raise ValueError(f"{name} must be at least one tick")
        for name in ("lancefall_time", "wildbloom_time"):
            if to_ticks(getattr(self, name)) % to_ticks(self.ultimate_pulse):
                raise ValueError(f"{name} must be a whole number of pulses")
        if to_ticks(self.wave_interval) < 1:
            raise ValueError("wave_interval must be at least one tick")
        if min(self.waves_at_once, self.melee_per_wave, self.ranged_per_wave) < 0:
            raise ValueError("minion counts must not be negative")
        if self.heroes_per_team < 1:
            raise ValueError("heroes_per_team must be at least 1")
        if not self.roster or not {*self.roster, *self.red_roster} <= HEROES.keys():
            raise ValueError(f"roster must name heroes: {', '.join(HEROES)}")
        if self.lanes not in (1, 3):
            raise ValueError("lanes must be 1 or 3")
        if self.jungle not in (0, 1) or self.jungle > self.lanes // 3:
            raise ValueError("jungle must be 0, or 1 on a map with 3 lanes")
        if self.fog not in (0, 1):
            raise ValueError("fog must be 0 or 1")
        heroes = [self.stats_of(name) for name in HEROES]
        reach = max(self.lance_range, self.snare_range, self.lancefall_range, self.avalanche_range)
        reach = max(reach, *(hero.attack_range * (1.0 + self.farsight_range) for hero in heroes))
        reach += max(hero.radius for hero in heroes)
        if self.hero_sight < reach + max(self.base.radius, self.warden.radius):
            raise ValueError("a hero must see everything that it can hit")
        spawn_reach = self.spawn_jitter + self.hero.radius
        spawn_width = spawn_reach + 2.0 * self.hero.radius * (self.heroes_per_team - 1)
        if not (
            0.0 < self.tower_x - self.tower.radius
            and self.tower_x + self.tower.radius <= self.base_x - self.base.radius
            and self.base_x + self.base.radius <= self.hero_spawn_x - spawn_reach
            and self.hero_spawn_x + spawn_reach <= self.half_length
        ):
            raise ValueError(
                "tower, base and hero spawn must lie in that order between the centre "
                "and the edge of the map without overlapping"
            )
        if self.bridge <= max(hero.radius for hero in heroes):
            raise ValueError("a bridge must be wider than a hero")
        outermost = self.lane_gap if self.lanes == 3 else 0.0
        width = max(outermost + self.tower.radius, self.base.radius, spawn_width)
        if width > self.half_width:
            raise ValueError("half_width is too narrow for the units in the lane")

    def stats_of(self, hero: str) -> UnitStats:
        return self.hero if hero == "kestrel" else getattr(self, hero)

    def lineup(self, team: int = Team.BLUE) -> tuple[str, ...]:
        """The hero in each place of a team."""
        roster = (self.red_roster or self.roster) if team == Team.RED else self.roster
        return tuple(roster[i % len(roster)] for i in range(self.heroes_per_team))


TEAM = ("kestrel", "bastion", "willow")  # in this order, over and over


def one_lane(heroes_per_team: int = 1) -> MatchConfig:
    """The small map. A duel is Kestrel against Kestrel, and in 2v2 each has a Bastion."""
    return MatchConfig(heroes_per_team=heroes_per_team, roster=TEAM)


def three_lanes(heroes_per_team: int = 5) -> MatchConfig:
    """The larger map, with a tower in each lane. A base is open once any of its towers falls."""
    return MatchConfig(
        heroes_per_team=heroes_per_team,
        lanes=3,
        jungle=1,
        fog=1,
        roster=TEAM,
        half_length=43.0,
        half_width=22.0,
        base_x=35.0,
        hero_spawn_x=39.5,
        tower_x=20.0,
        wave_x=32.0,
        time_limit=720.0,
        siege_from=240.0,
        siege_growth=0.35,
    )


MAPS: dict[str, Callable[[int], MatchConfig]] = {"lane": one_lane, "three-lanes": three_lanes}


DURATIONS = frozenset(
    {
        "time_limit",
        "respawn_time",
        "respawn_per_level",
        "attack_lock",
        "wave_interval",
        "siege_from",
        "camp_respawn",
        "warden_first",
        "warden_respawn",
        "blessing_time",
        "fracture_time",
        "lance_cooldown",
        "slipstep_time",
        "slipstep_cooldown",
        "quake_stun",
        "quake_cooldown",
        "bulwark_time",
        "bulwark_cooldown",
        "snare_root",
        "snare_cooldown",
        "mend_cooldown",
        "ultimate_pulse",
        "lancefall_time",
        "lancefall_cooldown",
        "avalanche_stun",
        "avalanche_time",
        "avalanche_cooldown",
        "wildbloom_root",
        "wildbloom_time",
        "wildbloom_cooldown",
        "renew_cooldown",
        "wellspring_cooldown",
        "recall_time",
    }
)

# The plain numbers of MatchConfig as one record for the compiled loop, durations in ticks.
RULES = np.dtype(
    [
        (f.name, "i8" if f.type is int or f.name in DURATIONS else "f8")
        for f in fields(MatchConfig)
        if f.type in (int, float)
    ]
)


def rules_record(config: MatchConfig) -> np.void:
    rules: np.void = np.zeros(1, RULES)[0]
    for name in RULES.names or ():
        value = getattr(config, name)
        rules[name] = to_ticks(value) if name in DURATIONS else value
    return rules
