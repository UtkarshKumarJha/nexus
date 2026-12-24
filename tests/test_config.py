import math
from dataclasses import replace
from typing import Any

import pytest

from simulation import MatchConfig, UnitStats, to_ticks


def test_durations_convert_to_whole_ticks() -> None:
    assert to_ticks(1.0) == 20
    assert to_ticks(0.15) == 3
    with pytest.raises(ValueError, match="whole number"):
        to_ticks(0.07)


@pytest.mark.parametrize(
    "bad",
    [
        {"max_hp": 0.0},
        {"radius": 0.0},
        {"move_speed": -1.0},
        {"attack_damage": math.nan},
        {"attack_range": math.inf},
        {"attack_period": 0.0},
    ],
)
def test_impossible_unit_stats_are_rejected(bad: dict[str, float]) -> None:
    valid: dict[str, Any] = {"max_hp": 100.0, "radius": 0.5}
    UnitStats(**valid)
    with pytest.raises(ValueError):
        UnitStats(**valid | bad)


@pytest.mark.parametrize(
    "bad",
    [
        {"tower_x": 0.5},  # tower across the centre line
        {"tower_x": 23.0},  # tower on top of the hero spawn
        {"hero_spawn_x": 26.0},  # hero spawn inside the base
        {"half_length": 28.0},  # base over the edge
        {"half_length": math.inf},
        {"half_width": 1.0},
        {"half_width": math.nan},
        {"spawn_jitter": -0.1},
        {"spawn_jitter": math.nan},
        {"time_limit": 0.0},
        {"lance_speed": 1.0},  # still flying when the next one is ready
        {"slipstep_time": 0.0},
        {"respawn_time": 0.07},  # not a whole number of ticks
    ],
)
def test_impossible_maps_are_rejected(bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        replace(MatchConfig(), **bad)
