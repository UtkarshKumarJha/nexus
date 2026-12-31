# Agents for the whole match: 1v1, 3v3 and 5v5 with items and a siege

**State: finished. Three against three passed the rule. Five against five missed it by one point of one seed. The duels missed it.** The rule below was written and committed before the runs.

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

**Next:** the plan was to go on to 1200 updates after the teams. It was dropped on 31 December: all three heroes get new abilities, and agents have to start again with them.

## Results of three against three

Version 1000 of each run, 200 matches for each line, half on each side, seeds from 10^9, with the three heroes they trained with. The code of the game, the environment and the training is that of `bf7985e`. In brackets: the lower end of the 95% interval.

| | `h3-threes301` | `h3-threes302` | `h3-threes303` | Hunters against hunters | Asked |
|---|---|---|---|---|---|
| Wins against the pushers | 100% (97) | 72% (66) | 96% (93) | | above 50 |
| Wins against the hunters, never met before | 100% (97) | 74% (68) | 100% (97) | 52% | above 50 |
| Wins against its own version 500 | 100% (98) | 96% (92) | 95% (91) | | above 50 |
| A base falls, against the hunters | 100% | 100% | 100% | 100% | 80% |
| A base falls, against itself | 98% | 99% | 100% | | 80% |
| Kills with a teammate close by, against the hunters | 96% | 92% | 96% | 28% | above the hunters |
| Fractures used by a teammate, against the hunters | 55% | 48% | 51% | 6% | above the hunters |

**The rule is met by all three, in every point.** They walk as a group: against the hunters a teammate is close by for 74 to 84% of the time, for hunters it is 10%. The `wise` rewards ask for this: they pay for a kill with greater numbers and charge for dying outnumbered. Nothing in them pays for just walking together, or for using the fracture of a teammate.

**They look at each other.** Against a copy of itself that does not see its teammates, each wins 94 to 96% of the matches. This test is not part of the rule, because the blind side may only have become careful, as after the fall of its team.

Also tested, after the verdict and with 200 matches each:

- **Other line-ups.** With the heroes of both teams drawn by chance, which they never trained, they win 98%, 66% and 98% against the hunters.
- **Against each other** it goes like rock, paper, scissors: `302` beats `301` (71%), `303` beats `302` (78%), and `301` and `303` are equal (50%). So a good result against bots does not say who is best, and there is no single best team yet.

**What is not good yet**

- **They know one plan.** All three heroes push one lane together. `301` breaks the base of the pushers after 2.6 minutes, before the siege has begun and with fewer than two items for each hero. Bots walk alone and have no answer to that. Against themselves the matches take 6 to 8 minutes.
- **They leave the Wardens alone:** two were defeated in 4200 matches. They are right: [for three heroes the fight costs more than the prize is worth](2026-12-31-wardens.md).
- How strong each hero is in their hands was not measured, because both teams always had the same three.

## Results of five against five

Version 600 of each run, 200 matches for each line, half on each side, seeds from 10^9, with the five heroes they trained with. Trained with the code of `5a790ce`. In brackets: the lower end of the 95% interval.

| | `h5-fives501` | `h5-fives502` | `h5-fives503` | Hunters against hunters | Asked |
|---|---|---|---|---|---|
| Wins against the pushers | 82% (76) | 94% (89) | 62% (55) | | above 50 |
| Wins against the hunters, never met before | 92% (87) | 94% (90) | 85% (79) | 48% | above 50 |
| Wins against its own version 300 | 98% (96) | 98% (95) | 100% (98) | | above 50 |
| A base falls, against the hunters | 100% | 100% | 100% | 90% | 80% |
| A base falls, against itself | 98% | 90% | **68%** | | 80% |
| Kills with a teammate close by, against the hunters | 98% | 98% | 97% | 67% | above the hunters |
| Fractures used by a teammate, against the hunters | 68% | 69% | 65% | 25% | above the hunters |

**The rule is not met.** It asks for every seed. `501` and `502` meet all of it. `503` misses one point: when it plays against itself, one match in three is decided by the clock and not by a fallen base. It is also the weakest of the three against the pushers.

**They play together, all three.** A teammate is close by for 78 to 82% of the time against the hunters, for hunters it is 42%. With five heroes much of that comes by chance, as the hunters show, so the gap is smaller than for teams of three. Against a copy of itself that does not see its teammates, they win 100%, 100% and 92%. As before, this test is not part of the rule.

**What is not good yet**

- They had 600 updates, and the teams of three 1000. Each of them wins at least 98% against its own version 300, so they were still learning fast when the runs ended. Whether more updates bring `503` over the line was not tried.
- **They leave the Wardens alone:** the judged side defeated nine in 3000 matches.
- They were not tested with other line-ups, or against each other.

**Next:** the heroes get new abilities, and none of these agents can play them. The next teams start from nothing, with a rule of their own that is written first.
