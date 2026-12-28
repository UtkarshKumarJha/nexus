# Five ideas for the rewards, 2026-12-28

**Question:** do agents become better with the owner's five ideas: minions at the own tower first, weak heroes first, fair odds, regeneration in idle time, and no wasted abilities? Prices and reasons are in the [RL design](../RL_DESIGN.md#wise-rewards-on-trial).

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

`runs/d2-teams.eval.txt` has every number. The duels are still in training.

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
