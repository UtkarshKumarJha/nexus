# Development Workflow

## Before implementation
1. Read the relevant architecture and subsystem rules.
2. Inspect the repository, current branch, `git status`, and existing tests.
3. Restate the desired behavior and define acceptance criteria.
4. Identify the smallest vertical slice and affected interfaces.
5. Check current official docs for version-sensitive APIs.
6. Identify risks, unknowns, and whether a read-only specialist review would help.

## During implementation
- Work in small, reviewable increments.
- Keep game rules inside `simulation/`; keep observations/rewards in `environment/`; keep policy/training logic in `agents/` and `training/`; keep rendering/input in `godot_client/`.
- Add tests alongside behavior, not at the end.
- Use deterministic fixtures and seeded scenarios for game-rule tests.
- Avoid editing the same files concurrently through multiple agents.
- Do not add dependencies without stating the need and checking compatibility.
- Do not optimize based on intuition; profile first.

## Verification sequence
1. Run the narrowest relevant unit tests.
2. Run integration/environment API tests if affected.
3. Run lint, formatting, type checks, and broader tests that exist in the repo.
4. Run a headless match/episode when relevant.
5. Run the Godot headless import/build check when Godot files or resources change and the executable is available.
6. Benchmark only when performance behavior changed or a performance claim is being made.

Use commands discovered from the repository's actual configuration. Never assume a command exists. If a tool is unavailable, report the skipped check and why.

## Build, test, commit
One step at a time: build it, test it, commit it, then start the next.

1. Write the tests with the step, and see them fail for the right reason where practical.
2. Run every check: `uv run pytest`, `uv run mypy`, `uv run ruff check .`, `uv run ruff format --check .`.
3. Commit code, tests and documents together. Never commit a failing check.

- **Subject:** `area: what is now true`, in plain words, such as `towers: a hero who attacks under a tower becomes its target`.
- **Body:** only when there is something to add, usually a measurement, a surprise, or something tried and rejected.
- **Version:** each upgrade gets its own number and a line in `CHANGELOG.md`. `0.<milestone>.<step>`, so Milestone 1 is 0.1.x.
- **Size:** files under about 400 lines, functions under about 50.
- No AI attribution lines in commits.

## Completion report
- Summary of behavior delivered.
- Files changed and interfaces affected.
- Exact commands run and pass/fail/skip results.
- Evidence for performance or learning claims.
- Known limitations and possible regressions.
- Next smallest useful step.

## Research and design reviews
A design review should compare at least two plausible approaches when the decision is consequential. State assumptions, trade-offs, failure modes, and how the decision can be reversed. Prefer official documentation and primary sources for API facts. Record durable decisions in `docs/DECISIONS.md`.
