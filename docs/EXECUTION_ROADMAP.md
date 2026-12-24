# Roadmap

A milestone is finished when its checks pass, not when its files exist. Milestone N is version line 0.N.x, and each step in it is one version with its own commit, tag and entry in the [changelog](../CHANGELOG.md).

| | Milestone | Finished when |
|---|---|---|
| Built | **M0 Foundation** | Contracts, tests and evidence for the main technical choices exist |
| Built | **M1 1v1 lane** | A full match plays headless from first wave to destroyed base |
| Built | **M2 Environment** | PettingZoo's own API test passes; rewards and masks are tested |
| Next | **M3 First agent** | It beats the scripted pusher across 3 training seeds, with confidence intervals |
| | **M4 Self-play** | New generations beat older ones without forgetting the fixed opponents |
| | **M5 Godot client** | A live AI match can be watched |
| | **M6 Human and spectator** | A person can play a full match; replays reproduce it exactly |
| | **M7 Full MOBA** | 2v2, then three lanes and jungle, then 5v5, each measured before the next |

## Milestone 1: a complete 1v1 lane (built)

Seven steps, 0.1.1 to 0.1.7: attacks and death, abilities, solid bodies, minions, towers, scripted bots, speed. What had to hold, and what was measured:

| Condition | Result |
|---|---|
| The pusher beats the idle bot in all of 50 seeds, before the time limit | 50 of 50, from both sides |
| Two pushers stay an exact mirror to the last tick | Yes, and it ends in a draw |
| 200 random matches finish with every value within limits on every tick | Yes |
| Replays are identical, also without the compiler | Yes, over a complete match (one minute without the compiler) |
| 100,000 ticks/s on one core | 137,000 |

## Milestone 2: the environment (built)

Four steps, 0.2.1 to 0.2.4: observations, actions and masks, rewards, the PettingZoo environment.

| Condition | Result |
|---|---|
| Both teams see exactly the same in mirrored matches | Yes, in every decision of whole matches |
| Masked choices do nothing, allowed ones really happen | Yes, tried in the game at every decision of two matches |
| Hints cannot be farmed | Their discounted sum over real matches is zero |
| PettingZoo's own API and seeding tests pass | Yes, with warnings treated as errors |

## Milestone 3: the first trained agent (next)

| # | Step | Must be shown |
|---|---|---|
| 1 (done, 0.3.1) | **Many matches at once** in compiled code, with scripted opponents | Identical to playing the matches one by one; decisions per second measured |
| 2 (done, 0.3.2) | **PPO** with masks that depend on the chosen action | It solves a small problem with a known answer before it touches NEXUS |
| 3 (done, 0.3.3) | **Training runs** with configs, logs, checkpoints and recovery | A resumed run continues exactly where it stopped |
| 4 (done, 0.3.3) | **Evaluation** against fixed bots, one of them never used in training | Win rates with confidence intervals, and the metrics for bad habits |
| 5 | **The first agent** | Trained against idle, random and pusher with 3 seeds, the last checkpoint of each wins more than half of 200 matches against the pusher, with the whole 95% interval above one half |

**Most likely trouble:** exploration. Over 30 matches of random play, the first reward of any kind came after a median of 63 seconds, and blue hit the enemy hero in only one match.

## Known limits today

- Identical results are only promised on the same machine with the same lock file.
- No CI, because the repository has no remote yet. The four commands in the README are the full check.
- Godot is not installed. Fedora offers 4.7.2 (`sudo dnf install godot`). It is not needed before M5.

## Development log

### 2026-12-25: Milestone 0

- **Found:** the folder held only `CLAUDE.md` and `START_HERE.md`, inside a parent git repository belonging to an unrelated project. NEXUS now has its own repository.
- **Built:** `simulation/` with validated config, records, movement, map edges, win, loss and draw; two benchmarks; these documents.
- **Checked:** 34 tests, lint, formatting and types pass. Fifteen deliberate faults were put into copies of the simulation, and the tests caught all of them.
- **Corrected on the way:** the first PPO timing was taken while the laptop was busy and came out 2.5 times too slow. Repeating it on a quiet machine doubled the M1 speed target.
- **Fixed on the way:** Numba's disk cache kept using old constants after a config change (D-008).
