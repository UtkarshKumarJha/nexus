# Five ideas for the rewards, 2026-12-28

**Question:** do agents become better with the owner's five ideas: minions at the own tower first, weak heroes first, fair odds, regeneration in idle time, and no wasted abilities? Prices and reasons are in the [RL design](../RL_DESIGN.md#wise-rewards).

## Runs

Only `--rewards` differs from the agents they are compared with, which have the same seeds.

| New | Compared with | Heroes | Recipe |
|---|---|---|---|
| `d2-wise211`, `212`, `213` | `d1-team211`, `212`, `213` | Kestrel and Bastion | [Rewards for teamwork](2026-12-27-teamwork.md): 500 updates from nothing |
| `e1-wise101`, `102`, `103` | `c1-five101`, `102`, `103` | Kestrel alone | [Sixth round](2026-12-27-win-on-time.md): 500 updates from `a1-plain10x` |

## Rule, written before the first run

Decided for teams and for duels apart. 200 matches a pair, a draw counts half. `wise` becomes the recipe if

1. over the nine pairings of a new with an old agent, the new ones score at least 55%,
2. each new agent wins more than half of its matches against the pusher and against the hunter, with the whole 95% interval above one half.

Reported, one number for each idea: minions at the own buildings, how often a weak hero just out of reach is chased and gets away, deaths and kills in uneven fights, hp and mana on average, ultimates that reach nobody.

## Results for teams, 2026-12-28

`runs/d2-teams.eval.txt` has every number. The duels follow below.

| 200 matches each | Pusher | Hunter, 95% interval | Score against `d1-team211`, `212`, `213` |
|---|---|---|---|
| `d2-wise211` | 100% | **39.0%, from 32.5%** | 45%, 52%, 51% |
| `d2-wise212` | 99.5% | 59.0%, from 52.1% | 52%, 57%, 54% |
| `d2-wise213` | 99.0% | 61.5%, from 54.6% | 55%, 63%, 55% |

**Both parts of the rule fail for teams.** The new agents score 53.6% over the nine pairings and needed 55%, and one of three loses to hunters. `careful` stays the recipe for teams.

| One number for each idea, average of three seeds, 120 matches each | `wise` | `careful` |
|---|---|---|
| Enemy minions at the own buildings, minion-seconds a match | 22 | 25 |
| Deaths while outnumbered, a match | 1.49 | 1.28 |
| Kills while outnumbering, a match | 1.02 | 1.14 |
| Hp, mana on average | 79%, 60% | 79%, 54% |
| Ultimates that reach nobody | 4% | 3% |

- **Fights did not become fairer.** The teams die outnumbered slightly more often and use their own numbers slightly less. With three seeds as far apart as these, none of the differences is certain.
- **Ultimates were hardly ever wasted before,** so there was nothing to gain from that price.
- How often weak heroes get away was not measured for teams: `chase.py` only knows duels.
- **These teams were also paid for teamwork,** like the `d1-team` agents they are compared with. The runs had begun before [that trial](2026-12-27-teamwork.md#results-2026-12-28) was judged. Against `d1-solo213`, the best team without those rewards, they score 36%, 38% and 39%. This comparison was added afterwards and is not part of the rule.

## Results for duels, 2026-12-29

`runs/e1-duels.eval.txt` has every number.

| 200 matches each, won | Pusher | Hunter | Score against `c1-five101`, `102`, `103` |
|---|---|---|---|
| `e1-wise101` | 98% | 67% | 57%, 49%, 77% |
| `e1-wise102` | 100% | 97% | 34%, 27%, 67% |
| `e1-wise103` | 100% | 94% | 70%, 73%, 58% |

**Both parts of the rule hold for duels.** The new agents score 56.6% over the nine pairings and needed 55%. The weakest result against a bot, 67% against the hunter, has its 95% interval from about 60%. `wise` becomes the recipe for duels.

| One number for each idea, average of three seeds, 60 matches each | `wise` | `careful` |
|---|---|---|
| Enemy minions at the own buildings, minion-seconds a match | 17 | 26 |
| Weak heroes just out of reach that are killed in the end | 65% | 67% |
| Hp, mana on average | 71%, 49% | 69%, 48% |
| Ultimates that reach nobody | 11% | 19% |

- **It is a narrow pass.** The three seeds score 42%, 61% and 67%. One of three new agents is weaker than the old ones, and three seeds cannot rule out luck.
- **Two ideas show:** fewer minions reach the own buildings, and fewer ultimates are wasted. Chasing weak heroes and resting in idle time did not change. Uneven fights do not exist in a duel.
- `e1-wise101` was stopped after update 400 and continued a day later.

## Second trial for teams: rule, written before its runs

The first teams were also paid for teamwork, which had failed its own trial. `f1-wise211`, `212` and `213` repeat them with `--together 0`. They are compared with `d1-solo211`, `212` and `213`, which have the same seeds and differ only in `--rewards`. The rule is the same as above: at least 55% over the nine pairings, and every new agent wins more than half of its 200 matches against the pusher and the hunter, with the whole 95% interval above one half. There is no third trial: if it fails, teams keep `careful`.

## Results of the second trial for teams, 2026-12-30

`runs/f1-teams.eval.txt` has every number.

| 200 matches each | Pusher | Hunter, 95% interval | Score against `d1-solo211`, `212`, `213` |
|---|---|---|---|
| `f1-wise211` | 97.0% | **52.5%, from 45.6%** | 62%, 66%, 43% |
| `f1-wise212` | 73.5% | **44.5%, from 37.8%** | 87%, 78%, 76% |
| `f1-wise213` | 100% | 71.0%, from 64.4% | 69%, 74%, 55% |

**The first part of the rule holds, the second fails.** The new teams score 67.6% over the nine pairings and needed 55%. But two of three do not beat the hunters for certain. By the rule `careful` stays the recipe for teams, and there is no third trial.

| One number for each idea, average of three seeds, 120 matches each | `wise` | `careful` |
|---|---|---|
| Enemy minions at the own buildings, minion-seconds a match | 23 | 29 |
| Deaths while outnumbered, a match | 1.28 | 1.65 |
| Kills while outnumbering, a match | 1.24 | 1.07 |
| Hp, mana on average | 76%, 58% | 76%, 53% |
| Ultimates that reach nobody | 4% | 5% |

- **Without the rewards for teamwork the ideas look much better.** Fewer minions get through and fewer heroes die outnumbered, as intended. With three seeds none of these differences is certain.
- **The second part of the rule is hard for every recipe.** The old `d1-solo` teams win 48%, 31% and 78% against hunters, 52% on average; the new ones win 56%. They would have failed it too. That was known before this trial and the rule was not changed for it, so it is not changed now either.
- `f1-wise212` beats the other agents most clearly and the bots least. Agents mostly learn from playing against themselves, and what wins there does not always win against a simple bot.

## Were they trained enough? Rule, written before its runs, 2026-12-30

The owner suspects that the teams needed more training, and asked to go on. Their checkpoints do not decide it. 200 matches each, won against the hunter and against the pusher:

| Update | `f1-wise211` | `f1-wise212` | `f1-wise213` |
|---|---|---|---|
| 200 | 39%, 98% | 50%, 98% | 52%, 99% |
| 300 | 53%, 98% | 48%, 95% | 44%, 100% |
| 400 | 48%, 98% | 48%, 94% | 64%, 100% |
| 500 | 52%, 97% | 44%, 74% | 71%, 100% |

One still rose, one stood still and one became worse. So `g1-wise211`, `212` and `213` begin with these three and learn for 500 more updates, with everything else the same. Only the 100 updates with advice of a bot are left out, because they were for beginners.

200 matches a pair, a draw counts half:

1. **More training helps** if the three score at least 55% on average against the version they began with, and win on average at least 61% against the hunter (56% before).
2. **`wise` with 1000 updates becomes the recipe for teams** if, in addition, each of the three wins more than half of its matches against the pusher and against the hunter, with the whole 95% interval above one half.

There is no equally long run with the old rewards. So this cannot say which rewards are better after 1000 updates.

## Results of the longer training, 2026-12-30

Trained at `f836ec3`, 21 minutes for all three side by side. `runs/g1-teams.eval.txt` has every number.

| 200 matches each | Pusher | Hunter, 95% interval | Hunter before | Score against its own start | Score against `d1-solo211`, `212`, `213` |
|---|---|---|---|---|---|
| `g1-wise211` | 100% | 77.5%, from 71.2% | 52.5% | 99% | 100%, 99%, 99% |
| `g1-wise212` | 95.5% | 72.5%, from 65.9% | 44.5% | 95% | 100%, 96%, 94% |
| `g1-wise213` | 100% | 87.5%, from 82.2% | 71.0% | 99% | 98%, 97%, 95% |

**Both parts of the rule hold.** On average the teams score 98% against the version they began with (needed 55%) and win 79% against the hunter (needed 61%). Each beats both bots for certain. The owner was right: these teams had been trained too little. `wise` with 1000 updates is the recipe for teams.

| One number for each idea, average of three seeds, 120 matches each | After 500 | After 1000 |
|---|---|---|
| Enemy minions at the own buildings, minion-seconds a match | 23 | 14 |
| Deaths while outnumbered, a match | 1.28 | 0.32 |
| Kills while outnumbering, a match | 1.24 | 2.14 |
| Hp, mana on average | 76%, 58% | 72%, 57% |
| Ultimates that reach nobody | 4% | 7% |

- **Fair fights are where they grew most:** a quarter of the deaths while outnumbered, and nearly twice the kills with more heroes than the enemy.
- **Not everything improved:** a few more ultimates reach nobody, and they do not keep more health.
- **What this does not show:** whether the old rewards would have gained as much. Also, the learning rate began again at its full height. Going on that way and training longer cannot be told apart here.
- **The checkpoints were misleading.** Two of three teams looked finished after 500 updates, because the learning rate falls to zero at the end of every run.
- They hardly ever destroy the base (at most 1.5% of matches). They win on time.
