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

**Result:** not run yet.
