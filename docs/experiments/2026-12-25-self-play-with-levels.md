# Self-play with levels, 2026-12-25

**Question:** with levels, where a death costs experience and time, does self-play beat agents that only met bots, with every seed?

## Setup

- **Baseline:** seeds 21, 22 and 23, trained against idle, random and pusher for 800 updates. Never used in the training of others.
- **Self-play:** seeds 31, 32 and 33, trained a third each against themselves, their own earlier versions and the pusher for 1,000 updates.
- Everything else as in [the experiment before](2026-12-25-self-play.md), on the rules of 0.4.2.

```bash
uv run python -m training.run base-seed21 --seed 21 --updates 800 --threads 2
uv run python -m training.run level-seed31 --seed 31 --updates 1000 --opponents self past pusher --threads 2
```

## The rule, written before the runs

The last version of **every** self-play seed must

1. win more than half of 200 matches against **each** of the three baseline agents,
2. win more than half against each bot, with the whole 95% interval above one half,
3. win more than half against its own versions after 250 and 500 updates.

And averaged over the seeds, it must die less often than in 0.4.1, where it was 7.2 times per match against the pusher and 9.3 against the hunter.
