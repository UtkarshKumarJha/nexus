---
paths:
  - "tests/**/*.py"
  - "**/*test*.py"
  - "**/test_*.py"
---

# Testing and Quality Rules
- Tests should verify observable behavior, not private implementation details unless testing a critical invariant.
- Prefer deterministic tests with explicit seeds and small controlled scenarios.
- Use property-based or randomized tests only with reproducible seeds and useful failure output.
- For simulation tests, assert invariants and state transitions; for RL tests, validate API contracts, shapes, masks, termination/truncation, and reward decomposition.
- Avoid flaky timing assertions. Put performance thresholds in dedicated benchmark suites with recorded hardware/configuration.
- Test regressions for every fixed bug.
- Do not weaken or delete a test merely to make the suite pass. If a specification changes, update the test and document why.
