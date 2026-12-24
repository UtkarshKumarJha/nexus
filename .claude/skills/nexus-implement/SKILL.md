---
name: nexus-implement
description: Implement a scoped NEXUS task or approved milestone plan as a small vertical slice with tests, verification, and an honest completion report.
---

# NEXUS Implementation Workflow

1. Read the task/approved plan and relevant scoped rules. Inspect current branch, `git status`, and diffs.
2. Confirm acceptance criteria. If the plan has a dangerous ambiguity, stop and surface it; otherwise make a conservative, reversible assumption and state it.
3. Implement one coherent slice at a time. Preserve existing user changes and avoid unrelated refactors.
4. Keep subsystem ownership intact: simulation rules in `simulation/`; RL adapters/rewards/observations in `environment/`; policy/training in `agents/` and `training/`; rendering/input in `godot_client/`.
5. Add tests for behavior and boundary cases as you implement. Prefer deterministic seeds and small fixtures.
6. Run narrow checks after each slice; run broader checks before completion. Discover commands from actual project configuration.
7. If a check fails, diagnose root cause. Do not delete or weaken tests to force a green result.
8. Update docs and `docs/DECISIONS.md` when behavior or durable decisions change.
9. Inspect the final diff for accidental changes, dead code, TODOs presented as done, and security issues.

Do not commit or push unless requested. Do not report success without test evidence.

Completion report: behavior implemented, changed files, tests/commands with exact outcomes, remaining limitations, and next step.
