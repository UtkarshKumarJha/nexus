# The first agent, 2026-12-25

**Question:** can PPO learn the 1v1 lane from scripted opponents alone, well enough to beat the scripted pusher?

**Answer:** yes, with all three seeds. The agents also beat a bot they had never met. They win by sacrificing themselves, which the rules make too cheap.

## Setup

- Code `v0.3.4-1-g3173074`, PyTorch 2.16.0 on the CPU, i7-1360P, three runs at once with 2 threads each.
- Seeds 1, 2 and 3. 800 updates of 8,192 decisions, 6.6 million in total, about 20 minutes per run.
- 64 matches at once, a third each against idle, random and pusher, half on each side.
- Two layers of 256, learning rate 3e-4, discount 0.995, lambda 0.95, clip 0.2, entropy 0.01, 4 epochs of 1,024.

```bash
uv run python -m training.run m3-seed1 --seed 1 --updates 800 --threads 2
uv run python -m training.evaluate m3-seed1
```

The rule for success was committed before the runs started: more than half of 200 matches won against the pusher, with the whole 95% interval above one half, for every seed.

## Result

200 matches per opponent and seed, on seeds never used in training, last checkpoint, choices sampled from the policy. The hunter was never trained against.

| | Seed 1 | Seed 2 | Seed 3 |
|---|---|---|---|
| Wins against idle and random | 400 of 400 | 400 of 400 | 400 of 400 |
| **Wins against pusher** | **200 of 200** | **200 of 200** | **200 of 200** |
| 95% interval | 98.1-100% | 98.1-100% | 98.1-100% |
| ... by destroying the base | 100% | 99.5% | 96% |
| Wins against hunter | 200 of 200 | 200 of 200 | 200 of 200 |
| ... by destroying the base | 100% | 46.5% | 38.5% |
| Own deaths per match, pusher / hunter | 4.1 / 5.5 | 5.0 / 9.9 | 5.2 / 9.7 |

As a yardstick, the pusher itself never beat the hunter or another pusher (0 of 200 each, all draws under the rules of 0.3.3).

## What went wrong on the way

- **Everything became a draw.** Before 0.3.4, a match that ran out of time was a draw. Three trials against the pusher alone learned to wait: attacking risked -1, waiting cost nothing. Building hp now decides on time.
- **The pusher alone is a bad teacher.** With the new rule, a trial against only the pusher still lost 99.6% of its matches after 4 million decisions. Idle and random bots let an agent discover that buildings can be destroyed at all.

## Limits

- **Dying is a tactic.** The agents die 4 to 10 times per match to hit buildings. A death costs 8 seconds and heals everything. Levels, the next rule to be added, make it cost experience and time.
- Three fixed bots are a narrow world. Nothing here shows how the agents do against a person or against each other.
- The settings came from single trial runs, not from a search.
