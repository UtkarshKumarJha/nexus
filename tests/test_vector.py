from dataclasses import replace

import numba
import numpy as np
import pytest

from agents.arena import play_match
from agents.scripted import pusher, random
from environment.parallel import NexusLane
from environment.rewards import PARTS, POINT
from simulation import Kind, MatchConfig, Outcome, Team, new_match
from training.vector import Matches, Player, Rewards

SHORT = MatchConfig(time_limit=30.0)


def random_decisions(matches: Matches, rng: np.random.Generator) -> np.ndarray:
    """Random choices among the possible ones."""
    count, seats = matches.players.shape
    decisions = np.zeros((count, seats, 3), np.int64)
    for match in range(count):
        for seat in range(seats):
            action = rng.choice(np.flatnonzero(matches.action_masks[match, seat]))
            decisions[match, seat] = (
                rng.choice(np.flatnonzero(matches.move_masks[match, seat])),
                action,
                rng.choice(np.flatnonzero(matches.target_masks[match, seat, action])),
            )
    return decisions


def test_scripted_matches_end_exactly_as_when_played_one_by_one() -> None:
    players = [(Player.PUSHER, Player.RANDOM), (Player.RANDOM, Player.PUSHER)] * 3
    matches = Matches(players, seed=1)
    seeds, nothing = matches.seeds.copy(), np.zeros((len(players), 2, 3), np.int64)
    finals: dict[int, tuple[int, int]] = {}
    while len(finals) < len(players):
        ticks = matches.ticks.tolist()
        for match, over in enumerate(matches.step(nothing).tolist()):
            if over:
                finals.setdefault(match, (int(matches.outcomes[match]), ticks[match]))
    for match, (blue, red) in enumerate(players):
        bots = {Player.PUSHER: pusher, Player.RANDOM: random}
        alone = play_match(bots[blue], bots[red], int(seeds[match]))
        outcome, last_decision = finals[match]
        assert alone.outcome == outcome
        assert 0 < alone.tick - last_decision <= 4


@pytest.mark.parametrize("size", [1, 2])
def test_learners_see_and_earn_exactly_what_the_pettingzoo_environment_gives(size: int) -> None:
    config = replace(SHORT, heroes_per_team=size)
    matches = Matches([(Player.LEARNER, Player.LEARNER)] * 3, seed=2, config=config)
    rng = np.random.default_rng(0)
    environments = []
    for seed in matches.seeds:
        env = NexusLane(config)
        env.reset(seed=0)
        env.match = new_match(config, int(seed))
        environments.append(env)
    for _ in range(149):
        decisions = random_decisions(matches, rng)
        over = matches.step(decisions)
        assert not over.any()
        for match, env in enumerate(environments):
            orders = dict(zip(env.agents, decisions[match], strict=True))
            views, rewards, *_ = env.step(orders)
            assert (env.match.entities == matches.entities[match]).all()
            for seat, agent in enumerate(env.possible_agents):
                assert (views[agent]["observation"] == matches.observations[match, seat]).all()
                assert (views[agent]["target_mask"] == matches.target_masks[match, seat]).all()
                assert (views[agent]["action_mask"][1] == matches.action_masks[match, seat]).all()
                assert rewards[agent] == pytest.approx(matches.reward_parts[match, seat].sum())
    assert matches.step(random_decisions(matches, rng)).all()
    assert (matches.outcomes == Outcome.DRAW).all()


def test_finished_matches_start_again_with_new_seeds() -> None:
    matches = Matches([(Player.IDLE, Player.IDLE)] * 2, seed=3, config=SHORT)
    first, nothing = matches.seeds.copy(), np.zeros((2, 2, 3), np.int64)
    for _ in range(149):
        assert not matches.step(nothing).any()
    assert matches.step(nothing).all()
    assert (matches.seeds != first).all()
    assert (matches.ticks == 0).all()
    assert (matches.observations[:, :, 0] == 1.0).all()  # all the time is left


def test_the_number_of_threads_never_changes_a_result() -> None:
    def play(threads: int) -> bytes:
        numba.set_num_threads(threads)
        matches = Matches([(Player.PUSHER, Player.LEARNER)] * 8, seed=4)
        rng, log = np.random.default_rng(1), []
        for _ in range(200):
            matches.step(random_decisions(matches, rng))
            log.append(matches.reward_parts.copy())
        return np.array(log).tobytes() + matches.entities.tobytes()

    before = numba.get_num_threads()
    try:
        assert play(1) == play(min(4, numba.config.NUMBA_NUM_THREADS))
    finally:
        numba.set_num_threads(before)


def test_reward_parts_have_names() -> None:
    assert Matches([(Player.IDLE, Player.IDLE)], seed=0).reward_parts.shape == (1, 2, len(PARTS))


def test_other_rewards_change_the_pay_but_not_the_match() -> None:
    config = MatchConfig(time_limit=90.0)
    players = [(Player.PUSHER, Player.HUNTER), (Player.PUSHER, Player.IDLE)]
    games = {r: Matches(players, seed=4, config=config, rewards=r) for r in Rewards}
    nothing, paid = np.zeros((2, 2, 3), np.int64), {r: np.zeros((2, 2)) for r in Rewards}
    for _ in range(440):  # just before the end
        for rewards, game in games.items():
            assert not game.step(nothing).any()
            paid[rewards] += game.reward_parts.sum(axis=2)
    for game in games.values():
        assert (game.entities == games[Rewards.HINTS].entities).all()
    assert (paid[Rewards.POINTS] >= 0.0).all() and paid[Rewards.POINTS][:, 0].min() > 0.1
    difference = paid[Rewards.POINTS] - paid[Rewards.POINTS][:, ::-1]
    assert paid[Rewards.CONTEST] == pytest.approx(difference)
    assert (paid[Rewards.STAKES] <= paid[Rewards.POINTS]).all()


def test_beginners_can_be_paid_for_every_second_at_home() -> None:
    players = [(Player.IDLE, Player.PUSHER)]
    plain, paid = (Matches(players, seed=4, config=SHORT, rewards=Rewards.CAREFUL) for _ in "ab")
    paid.home, nothing, extra = 0.001, np.zeros((1, 2, 3), np.int64), np.zeros(2)
    for _ in range(100):  # 20 seconds
        plain.step(nothing), paid.step(nothing)
        extra += (paid.reward_parts - plain.reward_parts).sum(axis=2)[0]
    assert extra[0] == pytest.approx(0.020)  # the idle bot never leaves
    assert 0.0 < extra[1] < 0.004  # the pusher is on its way after a moment


@pytest.mark.parametrize("bases_stand", [True, False])
def test_a_win_on_time_can_be_worth_less_than_a_destroyed_base(bases_stand: bool) -> None:
    matches = Matches([(Player.LEARNER, Player.LEARNER)], seed=7, config=SHORT)
    matches.on_time = 0.5
    units = matches.entities[0]
    where = np.flatnonzero((units["kind"] == Kind.BASE) & (units["team"] == Team.RED))
    units["hp"][where] = 1.0 if bases_stand else 0.0
    nothing = np.zeros((1, 2, 3), np.int64)
    while not matches.step(nothing).any():
        assert (matches.reward_parts[0, :, 0] == 0.0).all()
    assert matches.outcomes[0] == Outcome.BLUE_WIN
    worth = 0.5 if bases_stand else 1.0
    assert matches.reward_parts[0, :, 0].tolist() == [worth, -worth]


def test_a_kill_can_pay_less_and_then_costs_the_victim_less() -> None:
    players = [(Player.HUNTER, Player.IDLE)]
    usual, cheap = (Matches(players, seed=4, config=SHORT, rewards=Rewards.CAREFUL) for _ in "ab")
    cheap.kill, nothing, difference = 2.0, np.zeros((1, 2, 3), np.int64), np.zeros((2, len(PARTS)))
    for matches, sign in ((usual, 1.0), (cheap, -1.0)):
        units = matches.entities[0]
        units["x"][:2], units["y"][:2], units["hp"][1] = [-4.5, -2.5], 0.0, 1.0
        for _ in range(10):  # 2 seconds
            matches.step(nothing)
            difference += sign * matches.reward_parts[0]
        assert units["kills"][0] == 1
    column = PARTS.index("deaths")  # where `kills` stand when points are paid
    assert difference[:, column].tolist() == pytest.approx([3.0 * POINT, -3.0 * POINT])
    assert np.count_nonzero(np.round(difference, 9)) == 2
