# First training with ultimates, heals and recall, 2026-12-26

**Question:** does an agent learn to use the new abilities sensibly, with the rewards of 0.11.1? A first look to get an idea, with **one seed and no rule set beforehand**. It decides nothing.

**Answer:** yes for healing and recall. The agent heals far more readily when it is hurt, and keeps doing so long after its lessons ended. It fights well: 100 of 100 matches against the pusher. But it **hardly ever destroys a base**, and self-play made it worse against the hunter, a bot it has never met.

## Setup

1v1 on the rules of 0.11.1 (`3d6b5a5`), seed 101, 64 matches at once, one processor core for each run, no graphics card.

| Run | Start | Opponents | Updates | Decisions | Time |
|---|---|---|---|---|---|
| `a1-plain101` | nothing, lessons for 100 updates | idle, random, pusher | 250 | 2.0 million | 5 min |
| `a1-explore101` | the same | the same | 250 | 2.0 million | 5 min |
| `a1-plain101-self` | `a1-plain101` | itself, its past twice, pusher | 500 | 5.1 million | 9 min |

```bash
uv run python -m training.run a1-plain101 --seed 101 --opponents idle random pusher --rewards careful --lessons 100 --updates 250
uv run python -m training.run a1-explore101 --seed 101 --opponents idle random pusher --rewards careful --lessons 100 --updates 250 --explore 0.01 --explore-updates 150
uv run python -m training.run a1-plain101-self --seed 101 --start a1-plain101 --opponents self past past pusher --rewards careful --updates 500
```

Self-play went on from `a1-plain101` because it did better against the pusher, which it trains with. The hunter had no say in that.

## Who wins

Won, with the 95% interval. 100 matches against bots, 200 against agents.

| | Idle, random | Pusher | Hunter, never met | `a1-plain101` | `a1-explore101` |
|---|---|---|---|---|---|
| `a1-plain101` | 100% | 95% (89-98) | 93% (86-97) | | |
| `a1-explore101` | 100% | 83% (74-89) | 100% (96-100) | | |
| `a1-plain101-self` | 100% | 100% (96-100) | **72%** (63-80) | 88% (82-91) | 83% (77-87) |

Against its own version after half of self-play, the last one won 45%, lost 28% and drew 27%.

| Each match | Pusher: kills, deaths | Hunter: kills, deaths | Lances that hit a hero, pusher and hunter |
|---|---|---|---|
| `a1-plain101` | 0.5, 2.5 | 2.4, 5.6 | 21%, 59% |
| `a1-plain101-self` | 1.6, 0.5 | 1.5, 4.0 | 69%, 67% |

## Does it know when to heal?

How often it chooses each ability when it could, by its own hp. `a1-plain101-self`, 60 matches against each bot, five decisions a second.

| | below 30% | 30-50% | 50-70% | 70-90% | above 90% |
|---|---|---|---|---|---|
| Renew, against the pusher | 4.4% | 4.1% | 1.9% | 0.8% | 0.4% |
| Renew, against the hunter | 6.7% | 2.6% | 1.6% | 1.0% | 1.2% |
| Recall, against the pusher | 3.8% | 3.0% | 1.5% | 0.8% | 0.1% |
| Recall, against the hunter | 1.6% | 1.2% | 0.4% | 0.2% | 0.1% |
| Wellspring, against both | 0.8-1.2% | 1.3-1.5% | 0.9-1.6% | 0.6-1.1% | 0.8-1.1% |

- **Renew and Recall follow need.** Below 30% hp they are 6 to 43 times as likely as above 90%. The lessons of the first 100 updates showed the agent how, but nobody told it to go on during the 650 updates after them.
- **Wellspring does not follow need.** Its reward is small, and it also heals minions, which may be the better use. Not examined.
- **It could be quicker.** At 7% for each decision, a badly hurt hero waits about three seconds before it heals.
- **Four of ten Renews against the pusher come below half hp.** It spends most of its life above that, so even rare choices add up there.

## How much it explores

At update 25, 36 to 38% of its moves were not its favourite ones, at update 250 18 to 20%, and self-play stayed at about 20%. For abilities it was 3 to 4% at first and 1 to 2% at the end. **Extra exploration (`--explore`) changed little** in these numbers, and with one seed the results do not say which run is better.

## What is not good yet

1. **Matches end on time.** Only 3% against the pusher and 1% against the hunter ended with a destroyed base. The rest were won by having more left after five minutes. Bases shoot since 0.9.5, heroes heal, and nobody finishes.
2. **Self-play narrows it.** It learned to beat itself and lost to a different style. One seed, so this may be luck.
3. **Four deaths a match against the hunter,** more than twice its kills.

## Next

More seeds of the same recipe before anything is changed. Then the endless matches: longer training first, and only if that does not help, the rules, for example stronger waves late in a match.
