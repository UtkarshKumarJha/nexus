import pytest

from simulation import MatchConfig, MatchState, new_match


@pytest.fixture
def match() -> MatchState:
    return new_match(MatchConfig(), seed=0)
