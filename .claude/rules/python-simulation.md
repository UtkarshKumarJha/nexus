---
paths:
  - "simulation/**/*.py"
---

# Python Simulation Rules
- This package owns authoritative gameplay rules. Do not import Godot bindings, FastAPI, PyTorch, PettingZoo, or rendering dependencies here.
- Keep the core engine runnable with the standard Python runtime plus explicitly declared simulation dependencies.
- Prefer explicit state transitions and typed inputs/outputs over hidden mutation. Document intentional mutation and update ordering.
- Use a fixed simulation step and seeded random generator(s). Never use module-global random state for gameplay randomness.
- Define and test update ordering: input/action application, movement, collision, combat, status effects, objectives, timers, termination.
- Keep wall-clock time out of deterministic game logic. Pass simulation time/delta explicitly.
- Avoid per-entity heavyweight allocations in hot loops. Profile before introducing Numba, vectorization, object pools, or data-oriented rewrites.
- Use stable entity identifiers; never rely on dictionary iteration or incidental object ordering for game outcomes.
- Add deterministic tests for boundary conditions, collision, targeting, damage, cooldowns, mana, death, respawn, and termination.
- Simulation state must be serializable for replay/debugging without coupling it to the renderer.
