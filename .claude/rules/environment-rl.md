---
paths:
  - "environment/**/*.py"
  - "agents/**/*.py"
  - "training/**/*.py"
---

# RL and Environment Rules
- Keep the environment adapter thin: it translates actions, invokes the simulation, builds observations/rewards, and implements the RL API. Do not duplicate gameplay rules.
- Validate action/observation spaces and dtypes at reset and step boundaries. Normalize continuous features and document ranges.
- Use explicit action masks for unavailable or invalid actions when supported by the chosen algorithm/API.
- Handle simultaneous actions consistently; document whether all actions are resolved from the same pre-step state.
- Separate individual rewards, team rewards, terminal outcome rewards, and shaping terms. Log reward components independently.
- Treat reward design as a hypothesis. Test for idle policies, farming loops, infinite kiting, suicide tactics, spawn trapping, and reward hacking.
- Keep training, validation, and held-out evaluation seeds/opponents separate. Do not tune on the final evaluation set.
- Record algorithm/config/version, random seeds, environment version, policy checkpoint, and evaluation metrics for each experiment.
- Evaluate win rate, objective progress, deaths, damage, match duration, and policy robustness; reward curves alone are insufficient.
- Start with small MLP policies and CPU execution. Measure before adding vectorized workers or algorithmic complexity.
- Never load Godot, render frames, or route training through HTTP/WebSocket APIs.
