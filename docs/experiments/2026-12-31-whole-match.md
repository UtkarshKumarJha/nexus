# Agents for the whole match: 1v1, 3v3 and 5v5 with items and a siege

**State: running.** The rule below was written and committed before the runs.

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

For teams also, against the hunters, compared with a team of hunters against hunters on the same seeds. Hunters fight side by side when they happen to meet, but none of them knows about its teammates, so they show how much looks like teamwork by chance:

4. **Together:** its share of kills with a teammate close by **and** its share of fractures used by another hero than the one who made them are both higher than those of the hunters.

A second test of teamwork is reported and is not part of the rule: the same agent plays against itself, and one side does not see its teammates. If it loses much, it uses what it sees of them. If it does not, rule 4 was met without looking. Blinding makes the view unusual, which costs something by itself, so this test alone would prove nothing.

Also reported: how strong each hero is in the hands of the agents (`training/balance.py --agent`), which items they buy, Wardens, deaths, healing.
