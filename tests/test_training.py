import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
import torch

from agents.actor import load_actor
from agents.checkpoints import checkpoints, load_policy
from agents.scripted import pusher, random
from simulation import (
    COMMAND,
    DECISION_TICKS,
    Action,
    EventKind,
    Kind,
    MatchConfig,
    Outcome,
    new_match,
    step,
)
from training.lane import Lane
from training.past import RIVALS, Past
from training.ppo import PPOConfig
from training.run import RunConfig, fading, read_config, train
from training.telemetry import STATS, record
from training.vector import Matches, Player

torch.set_num_threads(1)

SMALL = RunConfig(
    seed=1,
    matches=4,
    updates=4,
    save_every=2,
    hidden=16,
    ppo=PPOConfig(steps=16, minibatch=32, epochs=1),
)
TIMINGS = ("decisions_per_second", "share_of_time_playing")


def numbers(folder: Path) -> list[dict[str, float]]:
    rows = [json.loads(line) for line in (folder / "metrics.jsonl").read_text().splitlines()]
    return [{name: row[name] for name in row if name not in TIMINGS} for row in rows]


@pytest.mark.parametrize(
    ("opponents", "stop_after"), [(("pusher", "random"), 2), (("self", "past"), 2), (("past",), 3)]
)
def test_a_resumed_run_ends_exactly_like_one_that_never_stopped(
    tmp_path: Path, opponents: tuple[str, ...], stop_after: int
) -> None:
    through, stopped = tmp_path / "through", tmp_path / "stopped"
    config = replace(SMALL, opponents=opponents)
    train(through, config)
    train(stopped, config, stop_after=stop_after)
    with (stopped / "metrics.jsonl").open("a") as log:
        # An update that ran after the checkpoint and was lost.
        log.write(json.dumps({"update": stop_after + 1}) + "\n")
    train(stopped)
    assert numbers(through) == numbers(stopped)
    assert [int(path.stem[-6:]) for path in checkpoints(through)] == [0, 2, 4]
    one, two = (load_policy(checkpoints(f)[-1]).state_dict() for f in (through, stopped))
    assert all(torch.equal(one[name], two[name]) for name in one)
    newest = checkpoints(through)[-1]
    alone, whole = load_actor(newest), load_policy(newest).player()  # without PyTorch, and with it
    assert alone.sizes == whole.sizes
    assert all((a == b).all() for a, b in zip(alone.weights, whole.weights, strict=True))


def test_help_for_beginners_fades_to_nothing() -> None:
    assert [fading(number, 4) for number in (1, 2, 3, 4, 5, 9)] == [1.0, 0.75, 0.5, 0.25, 0.0, 0.0]
    assert fading(1, 0) == 0.0  # never asked for


def test_a_run_can_begin_with_the_agent_of_an_earlier_one(tmp_path: Path) -> None:
    train(tmp_path / "bots", SMALL)
    config = replace(SMALL, start="bots", opponents=("self", "past"))
    train(tmp_path / "league", config, stop_after=1)
    assert read_config(tmp_path / "league") == config
    ends, begins = checkpoints(tmp_path / "bots")[-1], checkpoints(tmp_path / "league")[0]
    one, two = (load_policy(checkpoint).state_dict() for checkpoint in (ends, begins))
    assert all(torch.equal(one[name], two[name]) for name in one)


def test_agents_of_other_runs_play_among_the_past(tmp_path: Path) -> None:
    train(tmp_path / "other", SMALL, stop_after=1)
    config = replace(SMALL, opponents=("past",), guests=("other",), matches=8)
    train(tmp_path / "through", config)
    train(tmp_path / "stopped", config, stop_after=2)
    train(tmp_path / "stopped")  # and they come back after a break
    assert read_config(tmp_path / "stopped") == config
    assert numbers(tmp_path / "through") == numbers(tmp_path / "stopped")
    train(tmp_path / "alone", replace(config, guests=()))
    assert numbers(tmp_path / "through") != numbers(tmp_path / "alone")
    with pytest.raises(ValueError, match="need the opponent past"):
        train(tmp_path / "nobody", replace(SMALL, guests=("other",)))


def test_a_run_remembers_its_settings_and_is_never_overwritten(tmp_path: Path) -> None:
    folder = tmp_path / "run"
    train(folder, SMALL, stop_after=1)
    assert read_config(folder) == SMALL
    assert json.loads((folder / "config.json").read_text())["code"]
    with pytest.raises(FileExistsError):
        train(folder, SMALL)


def test_the_held_out_bot_cannot_be_trained_against(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="only for evaluation"):
        train(tmp_path / "run", RunConfig(seed=0, opponents=("pusher", "hunter")))


def test_a_learner_on_either_side_gets_its_own_reward_and_result() -> None:
    lane = Lane(
        Matches([(Player.LEARNER, Player.PUSHER), (Player.PUSHER, Player.LEARNER)] * 2, seed=5)
    )
    stay, last, over = torch.zeros((4, 3), dtype=torch.long), torch.zeros(4), torch.zeros(4) > 1
    while not over.all():
        rewards, ended = lane.step(stay)
        last[ended & ~over] = rewards[ended & ~over]
        over |= ended
    assert (last < -0.3).all()  # losing costs 1, minus the hints that were already paid
    assert lane.results == {(Player.PUSHER, "loss"): 4}


CASTS = {
    Action.ABILITY_1: "lances",
    Action.ABILITY_2: "slipsteps",
    Action.ULTIMATE: "ultimates",
    Action.SELF_HEAL: "self_heals",
    Action.AREA_HEAL: "area_heals",
    Action.RECALL: "recalls",
}


def test_stats_agree_with_the_events_of_the_same_match() -> None:
    config = MatchConfig(time_limit=120.0)
    matches = Matches([(Player.PUSHER, Player.RANDOM)], seed=6, config=config)
    match = new_match(config, seed := int(matches.seeds[0]))
    commands, bots = np.zeros(2, COMMAND), (pusher, random)
    expected = dict.fromkeys(STATS, 0.0)
    kinds = {Kind.HERO: "hero_damage", Kind.MINION: "minion_damage"}
    while match.outcome is Outcome.ONGOING:
        if match.tick % DECISION_TICKS == 0:
            for slot, bot in enumerate(bots):
                bot(match.entities, match.rules, match.tick, slot, seed, commands[slot])
        step(match, commands)
        for event in match.events:
            if event["source"] == 0 and event["kind"] == EventKind.DAMAGE:
                kind = Kind(int(match.entities["kind"][event["target"]]))
                expected[kinds.get(kind, "building_damage")] += float(event["amount"])
            if event["source"] == 0 and event["kind"] == EventKind.CAST:
                expected[CASTS[Action(int(event["amount"]))]] += 1.0
    while not matches.step(np.zeros((1, 2, 3), np.int64)).any():
        pass
    counted = dict(zip(STATS, matches.final_stats[0, 0].tolist(), strict=True))
    for name in ("hero_damage", "minion_damage", "building_damage", *CASTS.values()):
        assert counted[name] == expected[name], name
    assert counted["minion_damage"] > 0.0
    assert counted["lances"] > 0.0
    assert counted["kills"] == match.entities["kills"][0]
    assert counted["deaths"] == match.entities["deaths"][0]
    assert counted["ticks"] == match.tick
    assert (matches.stats == 0.0).all()  # the next match starts from zero


@pytest.mark.parametrize(("share", "low"), [(0.1, 1.0), (0.45, 1.0), (0.55, 0.0), (0.9, 0.0)])
def test_heals_in_need_are_counted_apart(share: float, low: float) -> None:
    match, stats = new_match(MatchConfig(), 0), np.zeros((2, len(STATS)))
    commands = np.zeros(2, COMMAND)
    match.entities["x"][0], match.entities["hp"][0] = -8.0, share * 600.0
    commands["action"][0] = Action.SELF_HEAL
    for _ in range(10):  # held for longer than it takes
        step(match, commands)
        record(match.entities, commands, match.events, len(match.events), match.rules, stats)
    counted = dict(zip(STATS, stats[0].tolist(), strict=True))
    assert (counted["self_heals"], counted["self_heals_when_low"]) == (1.0, low)


def test_versions_that_still_win_come_back_and_beaten_ones_hardly_ever() -> None:
    past = Past(seed=0)
    assert past.draw(0) == [0]
    assert sorted(past.draw(5)) == [0, 1, 2, 3, 4, 5]
    everyone = {(v, "loss" if v in (3, 17) else "win"): 9 for v in range(40)}
    past.remember(Counter(everyone | {(5, "win"): 1, (5, "draw"): 2}))
    assert past.points[3] == 0.0
    assert past.points[4] == 1.0
    assert past.points[5] == pytest.approx(2 / 3)
    draws = []
    for seed in range(200):
        past.seed = seed
        draws.append(past.draw(40))
    assert all(draw[0] == 40 and len(set(draw)) == RIVALS for draw in draws)
    times = Counter(version for draw in draws for version in draw)
    assert min(times[3], times[17]) > 3 * max(times[v] for v in range(40) if v not in (3, 5, 17))


def test_results_are_counted_for_each_rival() -> None:
    game = MatchConfig(time_limit=1.0)
    lane = Lane(
        Matches([(Player.LEARNER, Player.PAST), (Player.PAST, Player.LEARNER)] * 4, 0, game)
    )
    policy = lane.new_policy(hidden=8)
    lane.meet({3: policy.player(), 7: policy.player()})
    for _ in range(5):
        lane.step(policy.act(lane.views())[0])
    assert sum(lane.against.values()) == 8
    for version in (3, 7):
        assert sum(lane.against[version, result] for result in ("win", "draw", "loss")) == 4


def test_an_untrained_agent_gets_out_of_its_base() -> None:
    """Recall is nearly the only thing to do there, so with an even chance it would never leave."""
    torch.manual_seed(0)
    config = MatchConfig(time_limit=60.0, waves_at_once=0)
    lane = Lane(Matches([(Player.LEARNER, Player.IDLE)] * 8, seed=0, config=config))
    policy, away = lane.new_policy(hidden=16), 0.0
    for _ in range(290):
        lane.step(policy.act(lane.views())[0])
        away = max(away, float((lane.matches.entities["x"][:, 0] + config.hero_spawn_x).max()))
    recalls = lane.matches.stats[:, 0, STATS.index("recalls")]
    assert away > 10.0
    assert recalls.mean() < 2.0


def test_exploration_fades_and_is_reported(tmp_path: Path) -> None:
    config = replace(SMALL, explore=0.05, explore_updates=1)
    train(tmp_path / "run", config)
    first = json.loads((tmp_path / "run" / "metrics.jsonl").read_text().splitlines()[0])
    assert 0.5 < first["explores_moves"] < 1.0  # untrained: nine directions, equally likely
    assert 0.0 < first["explores_actions"] < 1.0
