"""Every tunable number in the simulation. Distances are world units, times are seconds."""

import math
from dataclasses import dataclass, field, fields

TICKS_PER_SECOND = 20
DT = 1.0 / TICKS_PER_SECOND


def to_ticks(seconds: float) -> int:
    """Convert a duration to ticks, refusing durations the fixed timestep cannot represent."""
    ticks = round(seconds * TICKS_PER_SECOND)
    if not math.isclose(ticks, seconds * TICKS_PER_SECOND, abs_tol=1e-9):
        raise ValueError(f"{seconds} s is not a whole number of {DT} s ticks")
    return ticks


@dataclass(frozen=True, slots=True)
class UnitStats:
    """Starting statistics of one kind of unit."""

    max_hp: float
    radius: float
    move_speed: float = 0.0
    max_mana: float = 0.0
    attack_damage: float = 0.0
    attack_range: float = 0.0
    attack_period: float = 1.0

    def __post_init__(self) -> None:
        for f in fields(self):
            value = getattr(self, f.name)
            if not (math.isfinite(value) and value >= 0.0):
                raise ValueError(f"{f.name} must be finite and not negative, got {value}")
        if self.max_hp == 0.0 or self.radius == 0.0:
            raise ValueError("max_hp and radius must be positive")
        if to_ticks(self.attack_period) < 1:
            raise ValueError("attack_period must be at least one tick")


@dataclass(frozen=True, slots=True)
class MatchConfig:
    """A 1v1 lane along the x axis, centred on the origin. Blue holds negative x, red positive.

    Positions are given for red. Blue's are their exact negation, which is what makes the two
    sides provably equal (docs/DECISIONS.md D-004).
    """

    half_length: float = 30.0
    half_width: float = 8.0
    base_x: float = 27.0
    hero_spawn_x: float = 23.0
    tower_x: float = 15.0
    spawn_jitter: float = 1.0
    time_limit: float = 300.0

    hero: UnitStats = field(
        default=UnitStats(
            max_hp=600.0,
            radius=0.5,
            move_speed=3.5,
            max_mana=300.0,
            attack_damage=55.0,
            attack_range=5.0,
            attack_period=1.0,
        )
    )
    tower: UnitStats = field(
        default=UnitStats(
            max_hp=1500.0, radius=1.0, attack_damage=120.0, attack_range=7.5, attack_period=1.0
        )
    )
    base: UnitStats = field(default=UnitStats(max_hp=2000.0, radius=1.5))

    def __post_init__(self) -> None:
        if to_ticks(self.time_limit) < 1:
            raise ValueError("time_limit must be at least one tick")
        if self.spawn_jitter < 0.0:
            raise ValueError("spawn_jitter must not be negative")
        spawn_reach = self.spawn_jitter + self.hero.radius
        if not (
            0.0 < self.tower_x - self.tower.radius
            and self.tower_x + self.tower.radius <= self.hero_spawn_x - spawn_reach
            and self.hero_spawn_x + spawn_reach <= self.base_x - self.base.radius
            and self.base_x + self.base.radius <= self.half_length < math.inf
        ):
            raise ValueError(
                "tower, hero spawn and base must lie in that order between the centre "
                "and the edge of the map without overlapping"
            )
        widest = max(self.tower.radius, self.base.radius, spawn_reach)
        if not widest <= self.half_width < math.inf:
            raise ValueError("half_width is too narrow for the units in the lane")
