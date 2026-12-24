# NEXUS Technical North Star

## Product goal
NEXUS is an original multi-agent MOBA game and research environment. Its long-term product combines a strategic MOBA match, CPU-efficient RL training, AI self-play, human-vs-AI gameplay, and a real-time spectator/replay experience.

## Core player experiences
1. **AI vs AI:** load policies and watch agents compete in a live match.
2. **Human vs AI:** a human controls one hero against trained policies.
3. **Human + AI team:** a human plays alongside AI teammates against an opposing team.
4. **Spectator/replay:** inspect live or recorded matches, telemetry, and policy decisions.

## System boundaries

### Simulation (`simulation/`)
Authoritative source of truth for world state and game rules. Runs headlessly, uses deterministic stepping and seeded randomness, and has no dependency on graphics, web servers, or neural-network frameworks.

### RL environment (`environment/`)
Adapts the simulation to Gymnasium/PettingZoo contracts. It owns observation construction, action decoding/masking, reward calculation, episode lifecycle, and wrappers. Training interacts with this API directly in-process.

### Learning (`agents/`, `training/`)
Owns policies, neural networks, opponent pools, self-play, experiment configuration, evaluation, metrics, and checkpoints. It must not reimplement game rules.

### Client (`godot_client/`)
Owns isometric presentation, input, animation, HUD, effects, camera, and interpolation. It renders state/events from the authoritative simulation. It must not determine combat outcomes independently.

### Runtime integration (`backend/`)
Only add a service layer when needed for live match orchestration, WebSocket communication, or process boundaries. Never put this service between the RL trainer and the in-process simulation.

## Known initial constraints
- Primary development OS: Fedora Linux.
- Training target: CPU-only; assume CUDA is unavailable.
- Game presentation: isometric 2.5D using Godot 4.
- Game simulation: Python numerical state, fixed-step design, no image-based observations.
- Initial RL API: PettingZoo Parallel API where simultaneous actions fit the game semantics; use Gymnasium-compatible spaces and tests.
- Initial algorithm: PPO baseline. Evaluate MAPPO/centralized training with decentralized execution when team coordination becomes a real requirement.
- Initial match: 1v1 single-lane vertical slice. Expand through 2v2 and systems validation before full 5v5.
- Human input: click-to-move/target-oriented controls; RL action space can remain discrete/factorized and need not mimic raw mouse events.

## Key design invariants
1. One authoritative rules implementation.
2. Headless training never launches the Godot client.
3. Fixed seed + same initial state + same actions should reproduce the same simulation result.
4. All game rules are testable without rendering.
5. RL rewards are not treated as proof of skill; evaluate against independent baselines and seeds.
6. Game state, observations, actions, events, and serialized snapshots have explicit schemas and versioning where they cross process boundaries.
7. Rendering may interpolate snapshots but must not change authoritative state.
8. Performance claims require repeatable benchmarks on recorded hardware/configuration.
9. Build original or properly licensed content; do not copy proprietary source or extract protected game assets.
10. Scope expands only after measurable acceptance criteria pass.

## Suggested first playable slice
- One small arena lane, one hero per team, basic movement and collision.
- Basic attack, two abilities, health/mana/cooldowns.
- Simple minion waves, one tower per team, one base per team.
- Match termination and clear victory/defeat.
- Deterministic scripted opponents before RL.
- Headless episode runner and core rule tests.

## Performance approach
Start with clarity and correctness. Profile simulation step time, environment throughput, policy inference, and memory. Use simple geometry and data-oriented structures where useful. Apply NumPy vectorization or Numba only when benchmarks show a real benefit. Begin with a small number of local environments and scale based on measured CPU/memory capacity.
