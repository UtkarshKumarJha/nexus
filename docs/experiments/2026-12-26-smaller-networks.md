# Does a duel need such a large network?

**Question.** Since 0.8.3, updating the network takes 70% of the processor time of a training run. Two things decide what an update costs: how wide the two layers are, and how often each piece of play is learned from. Both were taken over from common practice and never tested here.

**Four versions,** otherwise with the settings of the fourth reward round and `hints`: 1v1, 250 updates against idle, random and pusher with lessons fading over 100, then 500 against itself, its past and the pusher. Seeds 97, 98 and 99. All of them play the same number of matches; only the learning differs.

| Version | Width of a layer | Times each piece of play is learned from |
|---|---|---|
| `wide4`, the present one | 256 | 4 |
| `wide2` | 256 | 2 |
| `slim4` | 128 | 4 |
| `slim2` | 128 | 2 |

**Rule, written before the first run.** The version that needs the least processor time becomes the default if all of this holds:

1. Its three agents win at least 45% of 200 matches in each of the nine pairings with the three `wide4` agents on average, a draw counting half.
2. Each of its agents wins at least 95% of 200 matches against the pusher and against the hunter, whom none of them has met.
3. After 150 updates, its average against these two bots is at most 10 points below that of `wide4`, so it does not learn more slowly.

If none passes, everything stays as it is. These are also the first agents that learn with the river.
