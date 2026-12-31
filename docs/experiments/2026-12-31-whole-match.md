# Agents for the whole match: 1v1, 3v3 and 5v5 with items and a siege

**State: the duels are finished, the teams are running.** The rule below was written and committed before the runs.

## Question

0.12.0 changed the game so much that no earlier agent can play it: gold and items, ten levels, fractures, and buildings that weaken with time. Can agents learn it from nothing, and do teams of three and five **finish** their matches and **play together**?

## Runs

All with the rewards `wise`, half pay for a win on time, 100 updates of lessons from the pusher, and opponents drawn from itself, two of its past versions, and the pusher. Three seeds each, three runs at the same time with one thread.

| Runs | Game | Updates | Besides |
|---|---|---|---|
| `h1-ones101`, `102`, `103` | 1v1 on the lane | 600 | `--mixed`: the heroes of every match are drawn by chance |
| `h3-threes301`, `302`, `303` | 3v3 on three lanes: Kestrel, Bastion, Willow | 1000 | discount 0.998 |
| `h5-fives501`, `502`, `503` | 5v5 on three lanes: two Kestrels, two Bastions, Willow | 600 | discount 0.998 |

One trial with a duel (`p0-ones`, 200 updates, Kestrel only, rules of 0.12.0) was made before, to see that learning works at all: 95% against the pusher and 81% against the hunter in 100 matches. It does not count.

## The rule, written before the runs

The last version of **every** seed, in 200 matches for each line, on seeds that training never uses. The hunter is never met in training.

1. **Strong:** it wins more than half against the pusher and against the hunter, with the whole 95% interval above one half.
2. **Still learning:** it wins more than half against its own version from the middle of the run, in the same way.
3. **Finishes:** a base falls in at least 80% of its matches against the hunter, and against itself.

Added on 31 December before any of the duel agents was evaluated, because the rule did not say it: the duel agents are tested as they were trained, with the heroes of every match drawn by chance.

For teams also, against the hunters, compared with a team of hunters against hunters on the same seeds. Hunters fight side by side when they happen to meet, but none of them knows about its teammates, so they show how much looks like teamwork by chance:

4. **Together:** its share of kills with a teammate close by **and** its share of fractures used by another hero than the one who made them are both higher than those of the hunters.

A second test of teamwork is reported and is not part of the rule: the same agent plays against itself, and one side does not see its teammates. If it loses much, it uses what it sees of them. If it does not, rule 4 was met without looking. The blind side sees what it sees when all of its teammates have fallen (`training.evaluate --blind`), a view it knows from training but one that tells it to be careful, so this test alone would prove nothing.

Also reported: how strong each hero is in the hands of the agents (`training/balance.py --agent`), which items they buy, Wardens, deaths, healing.

## Results of the duels

Version 600 of each run, 200 matches for each line, half on each side, seeds from 10^9. Code: `0.12.2`, with `evaluate(mixed=True)`. In brackets: the lower end of the 95% interval.

| | `h1-ones101` | `h1-ones102` | `h1-ones103` | Asked |
|---|---|---|---|---|
| Wins against the pusher | 95% (91) | 96% (92) | 96% (92) | above 50 |
| Wins against the hunter, never met before | **61% (55)** | 55% (48) | 56% (just below 50) | above 50 |
| Wins against its own version 300 | 92% (87) | 85% (79) | 88% (82) | above 50 |
| A base falls, against the hunter | 94% | 94% | 97% | 80% |
| A base falls, against itself | 100% | 96% | 100% | 80% |
| Kills and deaths against the hunter | 0.8 and 3.9 | 0.7 and 3.4 | 0.8 and 3.5 | |

**The rule is not met.** Matches finish, and every run still gets better in its second half. But only one of three is surely better than the hunter. They win by pushing: the hunter kills them four times for each time they kill it, and they destroy its base all the same.

How strong the heroes are when an agent plays both sides, in 1200 matches for each agent (`training/balance.py --agent`), as the change in the chance to win against an average hero (+-2.8):

| | Kestrel | Bastion | Willow |
|---|---|---|---|
| `h1-ones101` | +5.0% | -10.5% | +5.5% |
| `h1-ones102` | -4.4% | -2.8% | +7.2% |
| `h1-ones103` | +9.8% | -8.5% | -1.3% |

Bots find the three equal. Agents do not agree with each other about Kestrel and Willow, so that is what each of them has learned and not the hero. All three are weakest with Bastion, who has to walk up to an enemy. Either he is harder to learn, or he is too weak against somebody who plays well. All agents buy boots first in every match. Quickstring and the plate are bought in fewer than 5% of all cases.

**Next:** the runs are not at their end, so they go on to 1200 updates after the teams, and are judged by the same rule on new seeds.
