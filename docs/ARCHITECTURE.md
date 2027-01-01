# Architecture

Everything here exists in code unless it is marked with a milestone, such as **[M1]**. Those parts are designs, not features.

## Parts and dependencies

| Package | Job | May import | Arrives |
|---|---|---|---|
| `simulation/` | The game: state, rules, outcome | Standard library, NumPy, Numba | M0 |
| `agents/` | Scripted bots, then learned policies | `simulation` | M1 |
| `environment/` | Observations, action masks, rewards, PettingZoo adapter | `simulation` | M2 |
| `training/` | PPO, self-play, evaluation, checkpoints | All of the above | M3 |
| `backend/` | Runs a live match at real-time speed for clients | `simulation`, `environment`, `agents`, FastAPI | M5 |
| `godot_client/` | Draws snapshots, sends player input | Nothing: it talks to `backend` over a WebSocket | M5 |

A test enforces the first row.

Training calls the simulation directly in the same process. It never goes through the backend or a socket.

`environment/observation.py` turns the state into what one hero sees. `environment/actions.py` turns a decision into a command and masks what cannot work. `environment/rewards.py` scores who is ahead. `environment/seat.py` does the first two for one hero of a single match, and `environment/parallel.py` wraps all of it for PettingZoo.

`training/vector.py` plays many matches at once on several threads, on the same functions.

`agents/policy.py` is the network that learns, in PyTorch. `agents/actor.py` plays with the same network without PyTorch: in live matches, in evaluations, and for the earlier versions that a learner meets.

Inside `simulation/`:

| File | Contents |
|---|---|
| `config.py` | Every tunable number, validated when created |
| `contracts.py` | Record layouts and enums shared with other packages |
| `kernel.py` | One compiled tick: the order of phases, recovery, outcome |
| `minions.py` | Waves, whom minions go for, how they march |
| `towers.py` | Whom towers shoot, and defending their hero |
| `movement.py` | Walking, dashing, solid bodies, the river |
| `combat.py` | Reach, attacks, collecting and settling damage |
| `abilities.py` | What each hero can cast, and projectiles in flight |
| `ultimates.py` | What an ultimate does after it was cast |
| `passives.py` | What each hero is good at all the time |
| `lanes.py` | Where the lanes and the river run |
| `creatures.py` | Camps and Wardens: resting, fighting back, the reward for a Warden |
| `levels.py` | Experience from deaths nearby, and what a level gives |
| `vision.py` | What a team sees |
| `match.py` | `new_match`, `step`, `state_hash` |
| `compiled.py` | Where compiled code is kept between two starts |
| `replay.py` | Recording a match and playing it again |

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
| `kind`, `team` | `HERO`, `TOWER`, `BASE`, `MINION`, `CAMP` or `WARDEN`; `BLUE`, `RED` or `NEUTRAL` |
| `hero` | Which hero this is: `KESTREL`, `BASTION` or `WILLOW` |
| `stunned_until`, `rooted_until`, `shield`, `shield_until` | What abilities have done to a unit |
| `home_x`, `home_y`, `strong_until` | Where a creature returns to, and until when a hero deals more damage |
| `attack_ready`, `ability_1_ready`, `ability_2_ready`, `ultimate_ready`, `self_heal_ready`, `area_heal_ready`, `locked_until`, `respawn_at` | Ticks at which a unit may attack, cast, walk, or live again |
| `recall_at` | When a hero that recalls will be home, or 0 |
| `ultimate_until`, `ultimate_x`, `ultimate_y` | Until when and where its ultimate works |
| `dash_until`, `dash_x`, `dash_y` | A dash in progress |
| `target` | Whom a tower or minion goes for: an entity slot, or -1 |
| `lane`, `lane_y`, `spawned_at` | The lane a minion belongs to, its distance from the middle of it, and the tick that tells apart minions reusing a slot |

Timers store the tick when something becomes ready, not a countdown, so idle timers cost nothing to update.

**Slot order matters.** Heroes come first, and the teams alternate, so `slot ^ 1` is always a unit's mirrored counterpart. The layout is heroes, towers, bases, minions, creatures. In a duel that is heroes 0-1, towers 2-3 and bases 4-5. Minions fill a fixed block (12 per team in each lane), and a dead minion's slot is reused. Teammates are therefore 2 slots apart.

### Command record

| Field | Meaning |
|---|---|
| `move_x`, `move_y` | Joystick vector. Length above 1 counts as 1 |
| `action` | `NONE`, `ATTACK`, `ABILITY_1`, `ABILITY_2`, `ULTIMATE`, `SELF_HEAL`, `AREA_HEAL`, `RECALL` |
| `target` | Entity slot, for `ATTACK` |
| `aim_x`, `aim_y` | World direction, for abilities |

AI, scripts and humans all use this record. Click-to-move turns a clicked point into `move` each tick, outside the rules, so there is only one kind of movement to get right.

### Event record

`MatchState.events` lists what happened during the last tick. Rewards, statistics, the HUD and sounds all read it, so none of them have to guess what happened by comparing states.

| Field | Meaning |
|---|---|
| `kind` | `DAMAGE`, `DEATH`, `RESPAWN`, `CAST`, `LEVEL_UP`, `HEAL`, `RECALL` when a hero has arrived at home |
| `source`, `target` | Entity slots, or -1. A death is credited to the first unit that hit on that tick, and heroes act first. If both teams hit a creature, the one that did more damage gets it, and a tie goes to nobody |
| `amount` | Damage dealt, hp healed, which ability was cast, or the level reached |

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

The 1v1 lane reaches 162,000 ticks/s (`benchmarks/simulation.py`, 0.11.0), or 6.1 µs per tick. `step` hands the rules over inside an array: Numba looks at every field of a bare record at each call, which took 6 µs more.

## Live matches

`python -m backend` plays matches at 20 ticks per second and shows them to every client that connects to `ws://127.0.0.1:8765/match`. It waits while nobody watches, and while a seat for a person is empty. It only accepts connections from the same computer.

| File | Contents |
|---|---|
| `players.py` | Who controls a hero: a scripted bot, a trained agent, a person |
| `human.py` | Turns clicks into the same commands that agents give, and refuses malformed orders |
| `live.py` | One match, tick by tick |
| `arena.py` | Match after match in real time, viewers, seats, recordings |
| `protocol.py` | The messages |
| `app.py` | The web server |

Messages are JSON objects with a `type`:

| From | Type | Contents |
|---|---|---|
| Server | `welcome` | First, and at every new match: protocol version, names, seed, map, time limit, how long a recall takes, what abilities cost, how far they go and how wide they are, the shop, size and time of the ultimates |
| Server | `snapshot` | After every tick: units, projectiles, ultimates at work, events (damage names the attack or ability that did it), outcome. About 1.7 kB for a duel. Above 3x speed only up to 60 a second, plus every tick in which a hero, building or jungle creature falls |
| Server | `stats` | Damage and healing of every hero: each second to spectators, after the match to players |
| Server | `seats` | Which heroes wait for a person |
| Server | `speed` | How fast the match is played, and the speeds a spectator can choose: none while people play |
| Server | `seat`, `refused` | The answer to `join`, or why a message was not accepted |
| Client | `join` | `seat`: the number of a free hero |
| Client | `order` | `order` is `walk`, `ability_1`, `ability_2`, `ultimate`, `self_heal`, `area_heal` or `recall` with `x` and `y`, `attack` with a unit's `target`, or `stop` |
| Client | `speed` | `speed`: one of the choices. It changes for everyone who watches |

`welcome` carries the protocol version, and the client refuses one it does not know. A client that falls two seconds behind is disconnected, so it can never slow down the match. Messages become binary only if measurement shows a need.

People may give a new order every tick, agents only every fourth. An agent plays exactly as it was trained.

`godot_client/` moves units smoothly from one snapshot to the next, on a clock of its own that stays 1.7 snapshots behind the server: snapshots never arrive exactly on time. It decides nothing about the game.

| File | Contents |
|---|---|
| `connection.gd` | WebSocket, version check, reconnecting |
| `world.gd` | Units between two snapshots, camera (in team matches it chooses the scene), light, mouse to world |
| `backdrop.gd` | The painted world of a map: one picture that hides units, flows, sways and falls to ruins |
| `figure.gd` | One unit: its model, its animations and the ring that says whose it is |
| `motion.gd`, `cloth.gd` | Moves the bones of heroes and creatures, and how their capes swing |
| `ranks.gd`, `march.gd` | Draws all soldiers of a kind in one go, without bones, and says which moment of which clip each shows |
| `import_body.gd` | Runs while characters are imported: a simple body for outline and shadow, and the movements of soldiers as a picture |
| `quality.gd` | Makes the picture simpler while there are too few frames |
| `swarm.gd` | Sparks, dust and stones: told once how they begin, then moved by the graphics chip |
| `effects.gd`, `bars.gd`, `tag.gd` | Shots, sparks and rings in the world. Health and numbers, drawn flat over it |
| `shapes.gd`, `shaders/` | Rings, crystals and shields that the others share, and how surfaces look |
| `assets/` | Pictures and models from `art/`. Its README lists them |
| `hud.gd`, `minimap.gd`, `feed.gd`, `scoreboard.gd` | Clock, health, abilities, seats, result, and an overview of team matches |
| `fog.gd` | Darkens what the own team does not see |
| `orders.gd` | Mouse and keys to orders |
| `speeds.gd` | Buttons for the speed of the match |

With fog of war, snapshots and observations are built for one team and leave out what it cannot see, so a changed client cannot reveal more. `simulation/vision.py` decides for both.

## Recordings

A match is its seed, its settings and its commands, so that is all `simulation/replay.py` saves, plus a fingerprint of the state every 5 seconds. Playing a recording runs the real game again and stops with an error if a fingerprint differs, for example after a rule change. `python -m backend --save` keeps every match in `replays/`.
