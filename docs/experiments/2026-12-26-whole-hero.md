# First training with ultimates, heals and recall, 2026-12-26

**Question:** does an agent learn to use the new abilities sensibly, with the rewards of 0.11.1? A first look to get an idea, **without a rule set beforehand**. It began with one seed; two more followed to see what was luck.

**Answer:** yes for healing and recall. All three agents heal far more readily when they are hurt, and keep doing so long after their lessons ended. They fight well: 94 to 100 of 100 matches won against the pusher. But they **hardly ever destroy a base**, and self-play makes them careful and, for two of three, worse against the hunter, a bot they have never met.

## Setup

1v1 on the rules of 0.11.1 (`3d6b5a5`, seeds 102 and 103 on `901c392` with the same rules), seeds 101, 102 and 103, 64 matches at once, one processor core for each run, no graphics card.

| Run | Start | Opponents | Updates | Decisions | Time |
|---|---|---|---|---|---|
| `a1-plain10x` | nothing, lessons for 100 updates | idle, random, pusher | 250 | 2.0 million | 4-5 min |
| `a1-plain10x-self` | `a1-plain10x` | itself, its past twice, pusher | 500 | 5.1 million | 9 min |
| `a1-explore101` | like `a1-plain101`, with more exploration at first | idle, random, pusher | 250 | 2.0 million | 5 min |

```bash
uv run python -m training.run a1-plain101 --seed 101 --opponents idle random pusher --rewards careful --lessons 100 --updates 250
uv run python -m training.run a1-plain101-self --seed 101 --start a1-plain101 --opponents self past past pusher --rewards careful --updates 500
uv run python -m training.run a1-explore101 --seed 101 --opponents idle random pusher --rewards careful --lessons 100 --updates 250 --explore 0.01 --explore-updates 150
```

## Who wins

Won, with the 95% interval. 100 matches against bots, 200 against the agent it grew from. All win at least 97 of 100 against idle and random.

| | Pusher | Hunter, never met | Its own beginner |
|---|---|---|---|
| `a1-plain101` | 95% (89-98) | 93% (86-97) | |
| `a1-plain102` | 66% (56-75) | 96% (90-98) | |
| `a1-plain103` | 81% (72-87) | 97% (92-99) | |
| `a1-plain101-self` | 100% (96-100) | **72%** (63-80) | 88% (82-91) |
| `a1-plain102-self` | 98% (93-99) | 94% (88-97) | 58% (51-64) |
| `a1-plain103-self` | 94% (88-97) | **78%** (69-85) | 88% (82-91) |

| Self-play, each match | Pusher: kills, deaths | Hunter: kills, deaths | Lances that hit a hero, pusher and hunter |
|---|---|---|---|
| Seeds 101, 102, 103 before | 0.5, 2.5 · 0.3, 3.9 · 0.3, 3.3 | 2.4, 5.6 · 1.8, 6.4 · 2.2, 6.2 | 21, 22, 25% · 59, 55, 48% |
| after | 1.6, 0.5 · 1.6, 2.0 · 1.5, 0.5 | 1.5, 4.0 · 2.4, 4.1 · 1.6, 3.1 | 69, 70, 73% · 67, 70, 65% |

## Does it know when to heal?

How often it chooses an ability when it could, by its own hp. After self-play, 60 matches against each bot, five decisions a second. Each field: against the pusher, against the hunter.

| | below 30% | 30-50% | 50-70% | 70-90% | above 90% |
|---|---|---|---|---|---|
| Renew, 101 | 4.4%, 6.7% | 4.1%, 2.6% | 1.9%, 1.6% | 0.8%, 1.0% | 0.4%, 1.2% |
| Renew, 102 | 3.0%, 6.7% | 1.7%, 5.0% | 1.7%, 4.0% | 1.6%, 1.1% | 0.6%, 0.8% |
| Renew, 103 | 10.8%, 10.8% | 4.0%, 4.2% | 2.2%, 1.2% | 0.9%, 0.3% | 0.2%, 0.1% |
| Recall, 101 | 3.8%, 1.6% | 3.0%, 1.2% | 1.5%, 0.4% | 0.8%, 0.2% | 0.1%, 0.1% |
| Recall, 102 | 2.7%, 1.5% | 1.5%, 1.0% | 0.9%, 0.5% | 0.3%, 0.2% | 0.1%, 0.0% |
| Recall, 103 | 3.9%, 1.7% | 2.0%, 1.2% | 1.6%, 0.7% | 0.8%, 0.6% | 0.2%, 0.1% |

- **Renew and Recall follow need** with every seed: below 30% hp they are at least five times as likely as above 90%. The lessons of the first 100 updates showed the agents how, but nobody told them to go on during the 650 updates after those.
- **Wellspring is nearly given up** by seeds 102 and 103: less than once a match, against three or four times a match by seed 101. With nobody else to heal it does little in a duel, and its reward is small.
- **They could be quicker.** At 7% for each decision, a badly hurt hero waits about three seconds before it heals.

## How much it explores

Seed 101: at update 25, 36 to 38% of its moves were not its favourite ones, at update 250 18 to 20%, and self-play stayed at about 20%. For abilities it was 3 to 4% at first and 1 to 2% at the end. **Extra exploration changed little:** `a1-explore101` won 83% (74-89) against the pusher and 100% (96-100) against the hunter. With one seed that does not say which is better.

## What is not good yet

1. **Matches end on time.** Bases shoot since 0.9.5, heroes heal, and nobody finishes. Self-play makes it worse:

   | Won by destroying the base, seeds 101, 102, 103 | Pusher | Hunter |
   |---|---|---|
   | Before self-play | 2, 0, 1% | 24, 23, 25% |
   | After | 3, 5, 2% | **1, 8, 1%** |

   After self-play they also need 2.0 to 3.3 minutes to beat a bot that does nothing, instead of 1.5, and `a1-plain102-self` did not manage it at all in 3 of 100 matches.
2. **Self-play narrows them.** Against the hunter they won 95% on average before and 81% after.
3. **Three to four deaths a match against the hunter,** more than their kills.

## Next

A win on time pays as much as a destroyed base, so whoever is ahead has no reason to risk anything. [The next experiment](2026-12-27-win-on-time.md) pays less for it.
