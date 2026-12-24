# Architecture

Everything here exists in code unless it is marked with a milestone, such as **[M1]**. Those parts are designs, not features.

## Parts and dependencies

| Package | Job | May import | Arrives |
|---|---|---|---|
| `simulation/` | The game: state, rules, outcome | Standard library, NumPy, Numba | M0 |
| `agents/` | Scripted bots, then learned policies | `simulation` | M1 |
| `environment/` | Observations, action masks, rewards, PettingZoo adapter | `simulation` | M2 |
| `training/` | PPO, self-play, evaluation, checkpoints | All of the above | M3 |
| `backend/` | Runs a live match at real-time speed for clients | `simulation`, `environment`, `agents` | M5 |
| `godot_client/` | Draws snapshots, sends player input | Nothing: it talks to `backend` over a WebSocket | M5 |

A test enforces the first row.

Training calls the simulation directly in the same process. It never goes through the backend or a socket.

`environment/observation.py` turns the state into what one hero sees. `environment/actions.py` turns a decision into a command and masks what cannot work. `environment/rewards.py` scores who is ahead. `environment/parallel.py` wraps all of it for PettingZoo.

`training/vector.py` plays many matches at once on several threads, on the same functions.

Inside `simulation/`:

| File | Contents |
|---|---|
| `config.py` | Every tunable number, validated when created |
| `contracts.py` | Record layouts and enums shared with other packages |
| `kernel.py` | One compiled tick: the order of phases, recovery, outcome |
| `minions.py` | Waves, whom minions go for, how they march |
| `towers.py` | Whom towers shoot, and defending their hero |
| `movement.py` | Walking, dashing, solid bodies |
| `combat.py` | Reach, attacks, collecting and settling damage |
| `abilities.py` | Casting, and projectiles in flight |
| `levels.py` | Experience from deaths nearby, and what a level gives |
| `match.py` | `new_match`, `step`, `state_hash` |

## The simulation contract

```python
new_match(config, seed) -> MatchState
step(state, commands)   -> None      # one tick, in place
state_hash(state)       -> str
```

- `MatchState` holds the config, its numbers as one record for the compiled loop, the entities, the projectiles, the tick, the outcome, and the events of the last tick. Nothing else affects the future of a match.
- `commands` is one `COMMAND` record per hero, and `commands[i]` drives `entities[i]`.
- A malformed command (wrong shape, a non-finite move) raises, and the state is unchanged.
- A well-formed command that is unavailable, such as an attack on cooldown, does nothing. People press buttons early, and so do policies.
- Stepping a finished match raises.

### Units and coordinates

- Distance is in world units and speed is in units per second. One unit is about one body width.
- The origin is the centre of the map. Blue holds negative x, red positive. The isometric view is purely the client's business.
- Time is counted in ticks of 0.05 s. Config durations are written in seconds and must be a whole number of ticks.

### Entity record

One row per unit in a NumPy structured array. Every field is 8 bytes.

| Fields | Meaning |
|---|---|
| `x`, `y`, `radius`, `move_speed` | Body and movement |
| `vx`, `vy` | How it really moved during the last tick, in units per second |
| `hp`, `max_hp`, `mana`, `max_mana` | Vitals. A unit with no hp is dead |
| `attack_damage`, `attack_range`, `attack_period` | Basic attack. The period is in ticks |
| `kills`, `deaths`, `level`, `experience` | Of a hero, during this match |
| `bounty` | Experience its death is worth |
| `kind`, `team` | `HERO`, `TOWER`, `BASE` or `MINION`; `BLUE` or `RED` |
| `attack_ready`, `ability_1_ready`, `ability_2_ready`, `locked_until`, `respawn_at` | Ticks at which a unit may attack, cast, walk, or live again |
| `dash_until`, `dash_x`, `dash_y` | A dash in progress |
| `target` | Whom a tower or minion goes for: an entity slot, or -1 |
| `lane_y`, `spawned_at` | The line a minion marches along, and the tick that tells apart minions reusing a slot |

Timers store the tick when something becomes ready, not a countdown, so idle timers cost nothing to update.

**Slot order matters.** Heroes come first, and the teams alternate, so `slot ^ 1` is always a unit's mirrored counterpart. Current layout: heroes 0-1, towers 2-3, bases 4-5. Minions fill a fixed block from slot 6 (12 per team), and a dead minion's slot is reused.

### Command record

| Field | Meaning |
|---|---|
| `move_x`, `move_y` | Joystick vector. Length above 1 counts as 1 |
| `action` | `NONE`, `ATTACK`, `ABILITY_1`, `ABILITY_2` |
| `target` | Entity slot, for `ATTACK` |
| `aim_x`, `aim_y` | World direction, for abilities |

AI, scripts and humans all use this record. Click-to-move turns a clicked point into `move` each tick, outside the rules, so there is only one kind of movement to get right.

### Event record

`MatchState.events` lists what happened during the last tick. Rewards, statistics, the HUD and sounds all read it, so none of them have to guess what happened by comparing states.

| Field | Meaning |
|---|---|
| `kind` | `DAMAGE`, `DEATH`, `RESPAWN`, `CAST`, `LEVEL_UP` |
| `source`, `target` | Entity slots, or -1. A death is credited to the first unit that hit on that tick, and heroes act first |
| `amount` | Damage dealt, which ability was cast, or the level reached |

A full buffer raises, because losing an event would silently corrupt rewards.

## Order of a tick

1. Check commands.
2. Heroes respawn or recover, and a wave that is due appears.
3. Minions and towers choose targets.
4. Everyone moves. Overlaps are then worked out for all units from the same positions and corrected together.
5. Attacks and casts add to a damage buffer.
6. Projectiles move and add to the damage buffer.
7. All damage lands at once and deaths are settled. Living heroes near a death gain experience. Towers turn on heroes who hurt their hero. Then the outcome is decided.

Because damage lands at once, two heroes can kill each other on the same tick and nobody wins by being updated first.

## Rules that must always hold

| Rule | Why | Checked by |
|---|---|---|
| Same config, seed and commands give the same bytes | Replays, debugging, honest experiments | `test_guarantees.py` |
| Compiled and uncompiled runs give the same bytes | The debugger shows the real game | `test_guarantees.py` |
| Mirrored commands give an exactly mirrored match | One policy can play both sides, and neither side has an edge | `test_match.py` |
| The simulation loads no graphics, network or learning code | Training never pays for them | `test_guarantees.py` |
| No randomness after the match starts | A replay is just config, seed and commands | Design rule (D-007) |

To keep the mirror exact while units push each other, pushes from a unit's own team and from the enemy team are summed separately. Floating-point sums depend on order.

Determinism is promised on one machine with one lock file. Another CPU or library version may differ in the last digit, so saved replays will also carry periodic state hashes to detect that.

## Speed

The game has to keep up with the learner. PPO on this laptop consumes 41,000-47,000 samples/s, which takes 82,000-94,000 ticks/s when both heroes learn and act every 4 ticks. The M1 target is therefore **at least 100,000 ticks/s on one core** for a full lane with minions, measured through `step` on a quiet machine. See [D-003](DECISIONS.md) and [D-006](DECISIONS.md).

The finished 1v1 lane reaches 137,000 ticks/s (`benchmarks/simulation.py`), or 7.3 µs per tick.

## Live matches [M5]

The backend runs the simulation at 20 ticks per second, loads frozen policy checkpoints, and sends each client a snapshot and the tick's events. Godot interpolates between snapshots. Every message carries a protocol version, and the client refuses a version it does not know. Messages start as JSON and become binary only if measurement shows a need.

With fog of war **[M7]**, both snapshots and observations are built for one viewer and leave out what that viewer cannot see.
