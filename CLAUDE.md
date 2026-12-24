# NEXUS — Claude Code Instructions

## Mission
Build NEXUS: a CPU-first, multi-agent MOBA simulator with a Python-authoritative simulation, a Godot 4 isometric 2.5D client, reinforcement-learning agents, live AI matches, human-vs-AI play, and replay/telemetry tools. The long-term target is a full 5v5 MOBA; delivery is incremental.

## Non-negotiable architecture
- `simulation/` is the authoritative game-state implementation. It must run headlessly and must not import Godot, FastAPI, PyTorch, or rendering code.
- `environment/` adapts the simulation to Gymnasium/PettingZoo. Training calls it directly in-process; it does not use HTTP or WebSockets.
- `agents/` and `training/` contain policies, opponent pools, training, evaluation, and checkpoint workflows. Keep gameplay rules out of these packages.
- `godot_client/` renders snapshots/events and sends human input. It is a client, never a second source of game rules.
- `backend/` is introduced only when live match orchestration or client communication requires it. Do not put it in the training hot path.
- Preserve deterministic, headless simulation and explicit, versioned boundaries between systems.

## Product direction and scope
- Final vision: original three-lane, 5v5 MOBA with heroes, minions, towers, bases, jungle camps, neutral objectives, abilities, buffs, fog of war, team play, spectator mode, and human-vs-AI.
- Build in validated slices. First prove a complete 1v1 lane match; expand to 2v2, map systems, and eventually 5v5 only after the current stage is measured and stable.
- Use original or properly licensed code, art, audio, names, maps, and characters. Genre inspiration is fine; do not extract or redistribute proprietary game assets/code.
- Favor gameplay depth and readable feedback over feature count. Do not build a large roster or elaborate art pipeline before the simulation loop works.

## Engineering behavior
- Be creative, curious, and technically skeptical. Challenge weak assumptions, propose alternatives, and explain material trade-offs. Do not rubber-stamp the user's or your own first idea.
- Think before coding: inspect the repository, trace existing flows, identify invariants, and formulate acceptance criteria. For non-trivial work, provide a concise plan before editing.
- Prefer the smallest complete vertical slice over broad scaffolding. Implement real behavior; label stubs and TODOs honestly.
- Do not invent APIs, dependency behavior, commands, benchmark results, or test results. Inspect installed versions and current official documentation when details may have changed.
- Avoid speculative abstractions, premature distributed systems, unnecessary dependencies, and overengineering. Optimize only after profiling.
- Never silently discard user changes, rewrite unrelated files, or perform destructive Git operations. Inspect `git status` and diffs before changes that could affect existing work.
- Commit each finished step once its checks pass, in the style of `docs/DEVELOPMENT_WORKFLOW.md`. Do not push, publish, delete data, alter system packages, or run privileged commands unless explicitly requested.

## CPU-first and simulation correctness
- Assume no CUDA/GPU is available for RL training. Use normalized numerical observations and compact policies; never require rendered frames for training.
- Headless training must not initialize Godot or render graphics.
- Use fixed-step simulation where appropriate, explicit random seeds, reproducible configuration, and isolated episode state.
- Start with a small number of parallel environments; benchmark before increasing workers. Avoid claiming a throughput target before measuring it on the actual machine.
- Keep simulation rules deterministic under a fixed seed and action sequence, except for explicitly documented sources of nondeterminism.
- Test game-rule invariants: movement, collision, damage, cooldowns, mana, death/respawn, targeting, objectives, rewards, termination, and observation correctness.

## RL standards
- Start with scripted baselines and a simple PPO policy; consider MAPPO/centralized training with decentralized execution when cooperative multi-agent tasks justify it.
- Separate training, validation, and held-out evaluation opponents/seeds. Track win rate and gameplay metrics, not reward alone.
- Detect reward hacking, idle policies, infinite kiting, kill farming, spawn trapping, and other degenerate strategies.
- Record configs, seeds, code revision, checkpoints, and evaluation results for every meaningful experiment.
- Do not claim agents have learned a behavior without repeatable evaluation evidence.

## Code quality and verification
- Follow existing project conventions. If the repository is new, establish conventions in `pyproject.toml`, tests, and docs rather than inventing parallel systems.
- Add or update tests for behavior changes. Prefer deterministic unit tests for rules and integration tests for complete episodes.
- Run the narrowest relevant checks first, then broader checks when practical. Report exact commands and results, including failures and skipped checks.
- Do not state “verified”, “working”, or “complete” unless you actually ran the relevant validation.
- Keep public interfaces typed and documented. Use structured logging; avoid broad exception swallowing and hidden global state.

## Efficient agent workflow
- Keep this file concise. Load detailed subsystem rules only when editing those paths; use skills for repeatable workflows and subagents for independent specialist analysis.
- Delegate only genuinely separable work. Avoid multiple agents editing the same files. Ask read-only reviewers to inspect; keep integration and final decisions with the main agent.
- Before finishing, summarize: changed files, behavior delivered, tests run/results, risks/limitations, and the next smallest useful step.
- Update `docs/DECISIONS.md` when a durable architectural decision changes. Update docs when actual commands, interfaces, or workflows change.

## Repository reality
The initial repository may be incomplete. Do not assume every planned directory, script, command, or dependency already exists. Inspect first, then update this file and the scoped rules to match the actual codebase. `simulation/`, `environment/`, `agents/` and `training/` exist; `backend/` and `godot_client/` do not yet. See `docs/EXECUTION_ROADMAP.md` for what is built and what is next.

Canonical checks: `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`.
