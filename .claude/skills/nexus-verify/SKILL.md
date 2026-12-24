---
name: nexus-verify
description: Verify NEXUS changes by discovering and running the repository's real tests, lint/type checks, headless match checks, and Godot validation where applicable.
---

# NEXUS Verification Workflow

1. Inspect the diff and determine which subsystems changed.
2. Discover actual commands from `pyproject.toml`, lockfiles, `Makefile`, task scripts, CI, and Godot project files. Do not assume commands exist.
3. Run narrow relevant checks first, then full relevant suites when practical.
4. For simulation changes, run deterministic rule tests and a headless match/episode if available.
5. For RL changes, validate Gymnasium/PettingZoo contracts, observation/action shapes, masks, termination/truncation, seeded resets, and a short smoke training/evaluation run if feasible.
6. For Godot changes, run headless import/editor checks and a launch/smoke check if Godot is installed and a graphical session is not required.
7. For performance claims, require a repeatable benchmark and record hardware/configuration. Do not treat a single informal run as evidence.
8. Report failures without hiding them. Distinguish fail, pass, and skipped/unavailable.

Output a verification table with check, exact command, result, and evidence/notes. Do not modify code just to make the report look green; propose fixes for failures.
