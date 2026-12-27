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
