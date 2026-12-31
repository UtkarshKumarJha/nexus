# Roadmap

A milestone is finished when its checks pass, not when its files exist. Milestone N is version line 0.N.x, and each step in it is one version with its own commit, tag and entry in the [changelog](../CHANGELOG.md).

| | Milestone | Finished when |
|---|---|---|
| Built | **M0 Foundation** | Contracts, tests and evidence for the main technical choices exist |
| Built | **M1 1v1 lane** | A full match plays headless from first wave to destroyed base |
| Built | **M2 Environment** | PettingZoo's own API test passes; rewards and masks are tested |
| Built | **M3 First agent** | It beats the scripted pusher across 3 training seeds, with confidence intervals |
| Built, with a known limit | **M4 Self-play** | New generations beat older ones without forgetting the fixed opponents |
| Built | **M5 Godot client** | A live AI match can be watched |
| Built | **M6 Human and spectator** | A person can play a full match; replays reproduce it exactly |
| Next | **M7 Full MOBA** | 2v2, then three lanes and jungle, then 5v5, each measured before the next |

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

## Milestone 3: the first trained agent (built)

Five steps, 0.3.1 to 0.3.5: many matches at once, PPO, training runs, evaluation, the first agent. Details in [the experiment](experiments/2026-12-25-first-agent.md).

| Condition | Result |
|---|---|
| Playing many matches at once changes nothing | Identical to one by one, 300,000 decisions/s on four threads |
| PPO solves a puzzle with a known best score | Over 0.95 of 1 |
| A resumed run continues exactly where it stopped | Yes, identical network at the end |
| All of 3 seeds win more than half of 200 matches against the pusher | 200 of 200 for each seed |
| The same against a bot never used in training | 200 of 200 for each seed |

## Milestone 4: self-play (built, with a known limit)

| # | Step | Must be shown | Result |
|---|---|---|---|
| 1 | **Self-play** against the current and earlier versions | With 3 seeds: beats the agents of Milestone 3 head to head, still beats every bot, and later versions beat earlier ones | **Partly.** Bots and earlier versions: all seeds. The first agents: 2 of 3 seeds ([experiment](experiments/2026-12-25-self-play.md)). Decided in step 3 |
| 2 | **Levels**: experience from deaths nearby | Exact mirror, random matches and speed target still hold | Yes: 138,000 ticks/s on one core, target 100,000 |
| 3 | **Self-play with levels** | The same as step 1, against bots and earlier versions, with fewer deaths per match than in step 1. "First agents" then means a baseline trained on bots with levels | **Partly.** Fewer deaths, and all bots beaten. One of 3 seeds loses to a baseline agent, another to its own past ([experiment](experiments/2026-12-25-self-play-with-levels.md)) |
| 4 | **Dangerous opponents come back**: earlier versions are drawn by how often they still win | The rule of step 3, with new seeds | **Narrowly missed.** All bots, 8 of 9 pairings with baseline agents, 5 of 6 with their own past. A fault that made beginners hide was found and fixed ([experiment](experiments/2026-12-25-self-play-with-levels.md)) |

## Milestone 5: the Godot client (built)

One step, 0.5.1. The server in `backend/` runs the match, and the client only draws it.

| Condition | Result |
|---|---|
| A live match is the same match as a headless one | Yes, identical state at the end |
| The client shows a whole match without an error or warning | Yes, tested with the real Godot in headless mode |
| Client and server notice when they do not fit together | Yes, by a version number in the first message |

## Milestone 6: human and spectator (built)

Two steps, 0.6.1 and 0.6.2: recordings, then seats for people.

| Condition | Result |
|---|---|
| A person can play with mouse and keyboard | Yes, tested by moving the mouse and pressing keys in the real client |
| A match played over the network is reproduced exactly from its recording | Yes, with a fingerprint every 5 seconds |
| Malformed messages from a client never disturb the match | Yes, each is refused with a reason |

Not shown yet: how the game feels. No person has played a whole match and judged its controls and balance.

## Milestone 7: full MOBA (in progress)

| # | Step | Must be shown | Result |
|---|---|---|---|
| 1 | **Teams** of several heroes | A duel is unchanged; teams are exact mirrors; teams can train | Yes |
| 2 | **Three lanes** on a larger map | The same, with bots that finish whole matches | Yes, 3v3 and 5v5. Equal teams of bots draw exactly |
| 3 | **Jungle** with camps and an objective | A camp is worth fighting, and neither team gains from the slot order | Yes. Bots ignore the jungle, so its value is for trained teams to show |
| 4 | **Fog of war** | Nothing hidden reaches an agent, a bot or a client | Yes. Moving a hidden enemy changes nothing that the other side gets |
| 5 | **More heroes** with different roles | Every ability and passive tested, usable by agents, bots and people | Yes. Balance between the heroes is not measured |
| 6 | **Spectators** can follow a team match | Minimap, events, scoreboard, what agents are doing | Yes |
| 7 | **Lessons**: beginners get past learning to hide | All of three trial teams beat the pusher team on the large map | Yes, within 100 updates ([experiment](experiments/2026-12-25-teams.md)) |
| 8 | **Trained teams**, from 2v2 to 5v5 | With 3 seeds each: beat teams of every bot, and their own earlier versions | 3v3 with items and siege: yes ([experiment](experiments/2026-12-31-whole-match.md)). 5v5: two of three seeds. The third wins, but too few of its matches against itself end with a fallen base |

## Known limits today

- Identical results are only promised on the same machine with the same lock file.
- No CI yet. The commands under Development in the README are the full check.
- The client's tests need Godot. They look for it in `.godot-bin/godot` and in the path, and are skipped without it.

## Development log

### 2026-12-25: Milestone 0

- **Found:** the folder held only `CLAUDE.md` and `START_HERE.md`, inside a parent git repository belonging to an unrelated project. NEXUS now has its own repository.
- **Built:** `simulation/` with validated config, records, movement, map edges, win, loss and draw; two benchmarks; these documents.
- **Checked:** 34 tests, lint, formatting and types pass. Fifteen deliberate faults were put into copies of the simulation, and the tests caught all of them.
- **Corrected on the way:** the first PPO timing was taken while the laptop was busy and came out 2.5 times too slow. Repeating it on a quiet machine doubled the M1 speed target.
- **Fixed on the way:** Numba's disk cache kept using old constants after a config change (D-008).
