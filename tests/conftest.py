import numba
import pytest

from simulation import MatchConfig, MatchState, new_match

numba.set_num_threads(1)  # tests play few matches, where more threads only cost time


@pytest.fixture
def match() -> MatchState:
    """A lane without minions, for looking at one rule at a time."""
    return new_match(MatchConfig(waves_at_once=0), seed=0)


@pytest.fixture
def lane() -> MatchState:
    """The complete game."""
    return new_match(MatchConfig(), seed=0)
