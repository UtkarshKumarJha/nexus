# Roadmap

A milestone is finished when its checks pass, not when its files exist. Milestone N is version line 0.N.x, and each step in it is one version with its own commit, tag and entry in the [changelog](../CHANGELOG.md).

| | Milestone | Finished when |
|---|---|---|
| Built | **M0 Foundation** | Contracts, tests and evidence for the main technical choices exist |
| Next | **M1 1v1 lane** | A full match plays headless from first wave to destroyed base |
| | **M2 Environment** | PettingZoo's own API test passes; rewards and masks are tested |
| | **M3 First agent** | It beats the scripted pusher across 3 training seeds, with confidence intervals |
| | **M4 Self-play** | New generations beat older ones without forgetting the fixed opponents |
| | **M5 Godot client** | A live AI match can be watched |
| | **M6 Human and spectator** | A person can play a full match; replays reproduce it exactly |
| | **M7 Full MOBA** | 2v2, then three lanes and jungle, then 5v5, each measured before the next |

## Milestone 1: a complete 1v1 lane (next)

Rules and numbers are in [GAME_DESIGN](GAME_DESIGN.md), records and tick order in [ARCHITECTURE](ARCHITECTURE.md). Do the steps in order; each leaves a working game and passing tests.

| # | Step | Must be shown by tests |
|---|---|---|
| 1 (done, 0.1.1) | **Attacks, damage, death.** Timer fields, event buffer, damage buffer, attack lock, respawn, fountain, mana regeneration | Exact damage and cooldown ticks; out-of-range and dead targets do nothing; two heroes can kill each other on one tick; respawn on the exact tick |
| 2 | **Lance and Slipstep.** Mana, cooldowns, one projectile per hero, dash | Mana is spent only on success; Lance hits the first unit in its path and never skips one; a dash stops at the map edge |
| 3 | **Bodies.** Units push apart; towers and bases are solid | No lasting overlap; nobody passes through a tower, even while dashing |
| 4 | **Minions.** Waves, slots, marching, targeting | Waves on schedule; reused slots carry nothing over; opposing waves meet in the middle |
| 5 | **Towers.** Targeting, switching to an attacking hero, base protection | Minions first; the switch happens and ends; base takes no damage while its tower stands |
| 6 | **Scripted bots** in `agents/`: idle, random, pusher | See below |
| 7 | **Benchmark** the real game through `step` | See below |

M1 is finished when:

- The pusher beats the idle bot in every one of 50 seeds, before the time limit.
- Pusher against pusher stays an exact mirror to the last tick, so it ends in a draw.
- 200 random-against-random matches run to an outcome with no errors, and hp, mana and positions stay within limits on every tick.
- The replay and uncompiled-equality tests cover a complete match with all of these systems.
- A full lane runs at 100,000 ticks/s or more on one core of a quiet machine.

**Most likely trouble:** step 3. Pushing bodies apart is where mirror equality and crowd behaviour usually break, so it comes before minions.

## Known limits today

- Heroes walk through towers and bases.
- Abilities raise `NotImplementedError`.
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
