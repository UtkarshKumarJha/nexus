# Self-play with levels, 2026-12-25

**Question:** with levels, where a death costs experience and time, does self-play beat agents that only met bots, with every seed?

**Answer:** usually, but not with every seed, so **the rule below was never met**, in five attempts. The fifth came closest: every agent beats every bot in 200 of 200 matches and wins 8 of 9 pairings with the baseline agents. The ninth was even, and one agent is only level with an earlier version of itself.

On the way, a fault in the learner turned up. Beginners often learned to hide, because the untrained critic expected large rewards ([why](#why-beginners-learned-to-hide)). That is fixed.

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

## Result

Code `v0.4.2-0-gc7cecf9`, 11 million decisions per self-play run. Wins in 200 matches, last version, on seeds never used in training. In brackets, the 95% interval where it matters.

| The last version against | Seed 31 | Seed 32 | Seed 33 |
|---|---|---|---|
| Baseline, seed 21 | 56% (49.1-62.7) | 57.5% (50.6-64.1) | 72.5% |
| Baseline, seed 22 | 79% | 86% | 93.5% |
| Baseline, seed 23 | 65% | 54% (47.1-60.8) | **46%** (39.2-52.9) |
| Itself after 250 updates | **36.5%** (30.1-43.4) | 69% | 100% |
| Itself after 500 updates | **27.5%** (21.8-34.1) | 88.5% | 66.5% |
| Itself after 750 updates | 56.5% | 66.5% | 56% |
| Pusher | 200 of 200 | 200 of 200 | 199 of 200 |
| Hunter, never met in training | 199 of 200 | 200 of 200 | 200 of 200 |
| Random, idle | 200 of 200 each | 200 of 200 each | 200 of 200 each |
| Own deaths per match, pusher / hunter | 4.7 / 10.9 | 5.4 / 9.2 | 4.0 / 5.7 |

| Part of the rule | Met? |
|---|---|
| 1. Beats each baseline agent | No: seed 33 loses to one of three |
| 2. Beats every bot | Yes |
| 3. Beats its own versions 250 and 500 | No: seed 31 loses to both |
| Fewer deaths than in 0.4.1 | Yes: 4.7 instead of 7.2 against the pusher, 8.6 instead of 9.3 against the hunter |

## What it means

- **Seed 31 went in a circle.** It learned something that its version 500 already knew how to beat. Earlier versions are drawn at random, whether they are dangerous or not, so a dangerous one seldom comes back.
- **A third of the practice is wasted.** The pusher loses every match after a third of the run, and still gets a third of all matches.

## Next

Draw earlier versions by how often they still win, as AlphaStar's league did (Vinyals and others, 2019), and give them half of all matches. Repeat with new seeds and the same rule.

# Second attempt: dangerous versions come back

## Setup, written before the runs

- **Changed:** eight earlier versions play at a time instead of four. The newest is always among them. The others are drawn by how badly the learner did when it last met them (`training/past.py`). Half of all matches are against earlier versions, a quarter against itself, a quarter against the pusher.
- **Self-play:** new seeds 41, 42 and 43, for 1,000 updates.
- **Unchanged:** the game, the baseline agents of seeds 21 to 23, and the rule above.

```bash
uv run python -m training.run league-seed41 --seed 41 --updates 1000 --opponents self past past pusher --threads 2
```

## Stopped after about 200 of 1,000 updates

Seed 43 beat the pusher in every match by then. Seeds 41 and 42 won 15% and 0%, and in 40 evaluation matches each they had not damaged a building once. They killed minions, reached level 5 and lost on time.

Every opponent they met hits back at a tower, so walking there only ever cost something. The baseline agents met idle and random bots first and had no such trouble. A trial with teams of three showed the same: without easy opponents they learned to hide, and with them they beat the pusher.

# Third attempt: easy opponents as well

## Setup, written before the runs

- **Changed:** the opponents are idle, random, pusher, self, past and past, a sixth of the matches each.
- **Self-play:** new seeds 51, 52 and 53, for 1,000 updates.
- **Unchanged:** everything else, including the baseline agents and the rule.

```bash
uv run python -m training.run league-seed51 --seed 51 --updates 1000 --opponents idle random pusher self past past --threads 2
```

## Stopped: seed 52 after 350 updates

Seed 52 never left home. It did not damage anything in 40 matches against the idle bot, so easy opponents did not help it. An untrained agent loses hp whenever it meets anyone, and staying away is the first thing it can learn. With five kinds of opponents, the few matches where fighting pays off did not outweigh the others.

Seeds 51 and 53 ran to the end as information only. Wins in 200 matches:

| The last version against | Seed 51 | Seed 53 |
|---|---|---|
| Baselines, seeds 21 / 22 / 23 | 89% / 89.5% / 81.5% | 87% / 89.5% / 51.5% |
| Itself after 250 / 500 / 750 updates | 85% / 77% / 48% | 88.5% / **42.5%** / 63% |
| Every bot | 200 of 200 | 200 of 200 |
| Own deaths per match, pusher / hunter | 5.2 / 8.3 | 3.5 / 6.7 |

# Fourth attempt: first the bots, then itself

All six agents that practised only against idle, random and pusher bots learned to win. So a run now has two parts.

## Setup, written before the runs

1. Seeds 61, 62 and 63 train against idle, random and pusher for 250 updates.
2. Each continues as a run of its own (`--start`) for 1,000 updates, a quarter of the matches each against the pusher and itself, and half against its earlier versions, chosen as before.

The baseline agents and the rule are unchanged. "Its own versions after 250 and 500 updates" means those of the second part.

```bash
uv run python -m training.run start-seed61 --seed 61 --updates 250 --threads 2
uv run python -m training.run league-seed61 --seed 61 --updates 1000 --start start-seed61 --opponents self past past pusher --threads 2
```

## Stopped in the second part

After the first part, only seed 61 beat the pusher. Seed 62 beat the idle bot in about 8 of 10 matches and the pusher in none. Seed 63 beat nobody. The second part did not free them: about 120 updates later both still lost every match against the pusher.

So bots alone are not enough either, and the sentence above about six agents was luck.

# Why beginners learned to hide

The critic guesses how much reward is still to come, and the actor learns from what turns out better or worse than that guess. Its last layer started with large random weights, so an untrained critic guessed rewards of up to 1.2. A whole match is worth about 1. So the first lessons were probably about wrong guesses and not about the game.

**Test:** short runs of 150 updates against idle, random and pusher, six seeds (1 to 6) for each setting. The code was the coming version for teams, in which experience counts at once and not only at the next level. A bot counts as beaten when an update won more than 90% of the matches against it.

| Setting | Beat idle | Beat the pusher |
|---|---|---|
| As before | 2 of 6 | 2 of 6 |
| Ten times more weight on trying things out (entropy 0.01) | 5 of 6 | 3 of 6 |
| Hints that count levels more and hp less | 4 of 6 | 3 of 6 |
| **Critic starts close to zero (chosen)** | **6 of 6** | **6 of 6** |
| Critic starts close to zero, and the other hints | 6 of 6 | 4 of 6 |

Six seeds are few. But all twelve runs with the new critic beat the idle bot by update 20, and seven of the eighteen others never did.

# Fifth attempt: a critic that starts at zero

## Setup, written before the runs

- **Changed:** the last layer of the critic starts with a hundredth of its former weights, like that of the actor.
- **Self-play:** new seeds 71, 72 and 73, in two parts as in the fourth attempt: 250 updates against bots, then 1,000 in self-play.
- **Unchanged:** the baseline agents and the rule. The baseline agents were trained with the old critic, and all three beat the pusher.

```bash
uv run python -m training.run start-seed71 --seed 71 --updates 250 --threads 2
uv run python -m training.run league-seed71 --seed 71 --updates 1000 --start start-seed71 --opponents self past past pusher --threads 2
```

This is the fifth attempt at the same rule. If it is met, that counts for these three seeds. It does not undo the four attempts before.

## Result

Code `v0.4.3-4-ga77398f`. In the first part, all three beginners learned to beat the pusher in about 9 of 10 matches. Wins in 200 matches, on seeds never used in training. In brackets, the 95% interval where it matters.

| The last version against | Seed 71 | Seed 72 | Seed 73 |
|---|---|---|---|
| Baseline, seed 21 | 99% | 64.5% | 64.5% |
| Baseline, seed 22 | 93% | **50%** (43.1-56.9) | 65% |
| Baseline, seed 23 | 58.5% (51.6-65.1) | 52.5% (45.6-59.3) | 72% |
| Itself after 250 updates | 65.5% | 68% | 77.5% |
| Itself after 500 updates | 81.5% | 88% | **48.5%** (41.7-55.4) |
| Itself after 750 updates | 76% | **38%** (31.6-44.9) | 53.5% |
| Pusher; hunter, never met; random; idle | 200 of 200 each | 200 of 200 each | 200 of 200 each |
| Own deaths per match, pusher / hunter | 5.2 / 7.0 | 4.3 / 8.2 | 3.5 / 8.3 |

| Part of the rule | Met? |
|---|---|
| Beats all three baseline agents | **No.** Seed 72 won 100, lost 98 and drew 2 against one, and the rule asks for more than half |
| Beats every bot | Yes, all seeds, all matches |
| Beats its own versions after 250 and 500 updates | **No.** Seed 73 won 97, lost 99 and drew 4 against the later one |
| Dies less often than in 0.4.1 | Yes. 4.3 against the pusher and 7.8 against the hunter, before 7.2 and 9.3 |

## What it means

- **Against the baselines, five attempts did not help.** The first agents of this page won 68% of those matches on average, these 69%.
- **Forgetting got milder.** In the first attempt one agent won only 27.5% against its own past. Here the worst value inside the rule is 48.5%. But seed 72 lost ground at the very end.
- Practising against bots alone already gives an agent about as strong as some self-play agents, with the same small network and the same rules. In a duel on one lane there may be little left to find.
- Not tested: larger networks, more matches at once, and much longer runs. Each run here had about an hour on two processor threads.

The rule stays as it was written, and it stays unmet. Teams come next, where there is more to learn.
