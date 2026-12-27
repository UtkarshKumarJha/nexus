# Should a win on time be worth less? 2026-12-27

**Question.** Agents of [the experiment before](2026-12-26-whole-hero.md) win nearly all matches on time and rarely destroy a base. When time runs out, the team with healthier buildings wins, and that pays the full reward of 1, exactly like a destroyed base. Does it help to pay only half, for the winner and as a loss for the loser? The rules of the game stay the same.

**Runs.** Only self-play changes. Each `b1-half10x` starts from the same beginner as `a1-plain10x-self`, which is the comparison, with the same seed and settings.

```bash
uv run python -m training.run b1-half101 --seed 101 --start a1-plain101 --opponents self past past pusher --rewards careful --updates 500 --on-time 0.5
```

**Rule, written before the first run.** Half pay becomes the recipe for self-play if all of this holds, averaged over the seeds 101, 102 and 103:

1. Of 100 matches against the pusher and 200 against its own beginner, the share won by destroying the base, averaged over both opponents, is at least 10 points higher than for the comparison.
2. It wins at most 5 points less against the pusher.
3. In 200 matches against the comparison agent of the same seed it scores at least 45%, a draw counting half.

The hunter stays out of the decision, because it is the bot no agent trains with. Its results are reported.

**Result: passed.** Half pay is the recipe for self-play from now on. Code `9cb320d`, 500 updates and about 10 minutes for each run.

| | Comparison, seeds 101, 102, 103 | Half pay, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Won by destroying the base: pusher | 3, 5, 2% | 12, 19, 60% | | |
| Won by destroying the base: own beginner | 5, 5, 1% | 18, 6, 37% | | |
| Both together | 4, 5, 2% | 15, 13, 48% | 3% to **25%** | at least 10 points more: yes |
| Won against the pusher | 100, 98, 94% | 100, 100, 100% | 97% to 100% | at most 5 points less: yes |
| Score against the comparison agent | | 82, 74, 80% | **79%** | at least 45%: yes |
| *Reported only:* won against the hunter | 72, 94, 78% | 100, 97, 100% | 81% to **99%** | |

- **They are better at everything, not only at finishing.** Each beats its comparison agent, and none is weaker against the hunter any more.
- **How much more they finish depends on luck.** Seed 103 gained 47 points, 101 gained 11 and 102 only 8.
- **Equal opponents still never finish.** Against the comparison agents, 1 to 3% of the matches ended with a destroyed base.

## Second round: nothing for a win on time

**Question.** If half pay helps, does no pay help more? With `--on-time 0`, a match that ends on time is worth as much as a draw. The points for minions, damage, kills and towers stay. The danger: whoever is behind loses nothing by waiting for the end.

**Runs.** `b2-none101`, `b2-none102` and `b2-none103`, like the runs above but with `--on-time 0`.

**Rule, written before the first of these runs,** when seeds 101 and 102 of half pay were known and 103 was not. No pay replaces half pay if, averaged over the three seeds:

1. The share won by destroying the base, measured as above, is at least 10 points higher than with half pay.
2. It wins at most 5 points less against the pusher.
3. In 200 matches against the half-pay agent of the same seed it scores at least 45%, a draw counting half.

**Result: failed, on all three points.** Half pay stays.

| | Half pay, average | No pay, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Won by destroying the base, both opponents | 25% | 11, 1, 0% | **4%** | at least 10 points more: no |
| Won against the pusher | 100% | 100, 91, 73% | 88% | at most 5 points less: no |
| Score against the half-pay agent | | 8, 9, 4% | **7%** | at least 45%: no |
| *Reported only:* won against the hunter | 99% | 75, 53, 75% | 68% | |

They fight instead of winning. Seed 103 kills the pusher 1.7 times a match, dies 0.1 times, and still wins only 73%: without pay for the end, the buildings at the end mean little to it, and the points for kills are what is left.

## Third round: three times as long

**Question.** With half pay, does more self-play still help? Runs so far stop after 500 updates, 10 minutes.

**Runs.** `b3-long101`, `b3-long102` and `b3-long103`: the same beginners, seeds and settings as `b1-half10x`, with 1,500 updates instead of 500.

**Rule, written before the first of these runs.** The longer run becomes the recipe if, averaged over the three seeds:

1. In 200 matches against the half-pay agent of the same seed it scores at least 60%, a draw counting half.
2. The share won by destroying the base, measured as above, is not lower.
3. It wins at least 95% against the pusher.

**Result: failed.** 500 updates stay the recipe. Code `5fae330`, 33 minutes for each run, three at once.

| | Half pay, 500 updates | 1,500 updates, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Score against the half-pay agent | | 31, 38, 57% | **42%** | at least 60%: no |
| Won by destroying the base, both opponents | 25% | 21, 11, 6% | **12%** | not lower: no |
| Won against the pusher | 100% | 100, 100, 100% | 100% | at least 95%: yes |
| *Reported only:* won against the hunter | 99% | 98, 98, 90% | 95% | |

**They hunt kills.** Against the half-pay agents they kill 4.2, 1.1 and 4.0 times a match and die 1.9, 0.5 and 0.6 times, and still two of three lose more often than they win. That is the kill farming the project watches out for: a kill pays 5 points at once, and the end of the match is too far away to count.

## Fourth round: a longer view

**Question.** With a discount of 0.995 a reward 40 seconds away counts for a third, one 100 seconds away for a twelfth. A match takes 300 seconds, so for most of it the points of the next fight are all an agent sees. Does a discount of 0.998, with a third left after 100 seconds, turn kills into wins?

**Runs.** `b4-far101`, `b4-far102` and `b4-far103`: like `b1-half10x`, 500 updates with half pay, plus `--discount 0.998`.

**Rule, written before the first of these runs.** The longer view becomes the recipe if, averaged over the three seeds:

1. In 200 matches against the half-pay agent of the same seed it scores at least 55%, a draw counting half.
2. The share won by destroying the base, measured as above, is not lower than with half pay.
3. It wins at least 95% against the pusher.

**Result: narrowly failed.** The usual discount stays. Code `2fddbda`, 10 minutes for each run, three at once.

| | Half pay | Longer view, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Score against the half-pay agent | | 79, 21, 57% | **52%** | at least 55%: no |
| Won by destroying the base, both opponents | 25% | 24, 21, 39% | 28% | not lower: yes |
| Won against the pusher | 100% | 100, 99, 100% | 100% | at least 95%: yes |
| *Reported only:* won against the hunter | 99% | 100, 80, 99% | 93% | |

From 21 to 79% with the same recipe: by now luck between seeds matters more than this setting. Three seeds are too few to see a small gain.

## Which agent is the best?

A league of the six agents from rounds one and four, 200 matches for each pair, a draw counting half. The score of the agent on the left in percent:

| | far103 | far101 | half103 | half101 | half102 | far102 | Average |
|---|---|---|---|---|---|---|---|
| **`b4-far103`** | | 62 | 62 | 79 | 68 | 98 | **74** |
| `b4-far101` | 38 | | 55 | 76 | 82 | 92 | 69 |
| `b1-half103` | 38 | 45 | | 62 | 60 | 91 | 59 |
| `b1-half101` | 21 | 24 | 38 | | 60 | 87 | 46 |
| `b1-half102` | 32 | 18 | 40 | 40 | | 77 | 41 |
| `b4-far102` | 2 | 8 | 9 | 13 | 23 | | 11 |

`b4-far103` beats every other one. It was picked out of six by these matches, so its numbers here are a little flattering. It wins 100 of 100 against the pusher and 99 against the hunter.

## Fifth round: guests

**Question.** Does an agent that also practises against agents of other seeds get stronger against styles it has never met?

**Runs.** `b5-guests101`, `b5-guests102` and `b5-guests103`: like `b1-half10x`, 500 updates with half pay and the usual discount, plus `--guests` with the two `b1-half` agents of the other seeds. They take two of the eight seats for rivals, about an eighth of all matches.

**Opponents for the decision.** The three `b4-far` agents. None of these runs meets them. In the league above, the `b1-half` agents scored 44, 42 and 58% against them, 48% on average.

**Rule, written before the first of these runs.** Guests become part of the recipe if, averaged over the three seeds:

1. In 200 matches against each of the three `b4-far` agents they score at least 58%, a draw counting half.
2. The share won by destroying the base, measured against the pusher and the own beginner, is not lower than with half pay, 25%.
3. They win at least 95% against the pusher.

**Result: failed.** No guests in the recipe. Code `994aa92`, three runs at once.

| | Half pay | With guests, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Score against the three `b4-far` agents | 48% | 44, 40, 37% | **41%** | at least 58%: no |
| Won by destroying the base, both opponents | 25% | 13, 7, 12% | **10%** | not lower: no |
| Won against the pusher | 100% | 100, 100, 99% | 100% | at least 95%: yes |
| *Reported only:* won against the hunter | 99% | 98, 97, 99% | 98% | |
| *Reported only:* score against the half-pay agent of the same seed | | 53, 47, 25% | 42% | |

**Kills again.** Against `b4-far101` the three kill 1.9, 2.9 and 2.2 times a match, die 1.0, 1.6 and 1.4 times, and lose three of four matches. When time runs out the healthier buildings win, and kills do not hurt a building.

## Sixth round: cheaper kills, under new rules

**The game changed first.** Since 0.11.25 a dead hero waits 20 seconds instead of 8, and home heals 30% per second instead of 10%. Everything above was measured under the old rules, so this round trains its own comparison.

**Question.** In rounds three and five agents killed more than they died and still lost. A kill pays 5 points at once, as much as a quarter of a tower's hp. Does a kill that pays 2 points make agents that win more?

**Runs.** Six, all like `b1-half10x`: 500 updates of self-play from the beginner `a1-plain10x`, with half pay for a win on time and the usual discount. `c1-five101`, `c1-five102` and `c1-five103` with a kill at 5 points, `c1-two101`, `c1-two102` and `c1-two103` with a kill at 2.

```bash
uv run python -m training.run c1-two101 --seed 101 --start a1-plain101 --opponents self past past pusher --rewards careful --updates 500 --on-time 0.5 --kill 2
```

What a kill pays, the victim loses. Dying to a tower or a minion still costs 5. The beginners learned under the old rules and prices, the same ones for both sides of the comparison.

**Rule, written before the first of these runs.** Seeds differ more than settings do, so each agent meets all three of the other price, and not only the one of its own seed. A kill pays 2 points from now on if:

1. In 200 matches for each of the nine pairs, the agents with cheap kills score at least 55% on average, a draw counting half.
2. Their share won by destroying the base, averaged over 100 matches against the pusher and 200 against the own beginner, is not lower than that of the others.
3. They win at least 95% against the pusher on average.

The hunter stays out of the decision. Its results are reported, and so are kills and deaths.

**Result: failed, clearly.** A kill keeps paying 5 points. Code `f14cd2a`, three runs at once.

| | Kill at 5, seeds 101, 102, 103 | Kill at 2, seeds 101, 102, 103 | Average | Rule |
|---|---|---|---|---|
| Score of each cheap one against all three others | | 38, 40, 28% | **36%** | at least 55%: no |
| Won by destroying the base, both opponents | 24, 12, 17% | 17, 32, 19% | 18% to 22% | not lower: yes |
| Won against the pusher | 100, 97, 97% | 96, 100, 98% | 98% to 98% | at least 95%: yes |
| *Reported only:* won against the hunter | 94, 81, 59% | 86, 80, 87% | 78% to 84% | |
| *Reported only:* kills and deaths of the cheap ones against the others | | | 1.2 and 2.5 a match | |

With cheap kills they fight worse and die twice as often as they kill. The owner of the project, who watches the matches, had said before the result that kills are not overpaid.

**The best agent under the new rules** is `c1-five102`. 200 matches for each pair, a draw counting half, the score of the agent on the left in percent:

| | five102 | five101 | five103 | far103 | Average | Won against the hunter |
|---|---|---|---|---|---|---|
| **`c1-five102`** | | 49 | 74 | 87 | **70** | 81 |
| `c1-five101` | 51 | | 73 | 72 | 65 | **94** |
| `c1-five103` | 27 | 28 | | 59 | 38 | 59 |
| `b4-far103`, trained under the old rules | 14 | 28 | 42 | | 28 | 80 |

The first two are about equally strong against each other.

**Weak enemies get away.** The owner saw agents turn to minions while an enemy hero was almost dead. Counted in 60 matches against the hunter for each of four agents:

- **Within reach** they hit a hero who would die from one attack in 90 to 100% of the cases, and a minion never (three of the four agents, 40 matches each).
- **Up to 4 units out of reach,** with less than a fifth of its hp and no tower near, they run after it in 52 to 71% of the decisions and hit a minion in 10 to 13%. 20 to 33% of these heroes get away. The hunter loses 10%.

So what is missing is the last step towards a weak enemy, and a price for kills does not teach it.

## What this leaves open

- **Equal agents still end on time.** In the league the first agent of each pair won at most 2% of the matches by destroying the base. For the second one it was not counted.
- **Kills may be paid too well.** In rounds three and five agents killed more than they died and still lost. A kill pays 5 points at once, and taking a quarter of a tower's hp pays the same. The sixth round tested that: they are not.
- **Three seeds show only large effects.** The same recipe gave 21 and 79%.
