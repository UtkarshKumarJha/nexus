---
name: nexus-review
description: Run an adversarial review of NEXUS changes, architecture, or a proposed design before merging or declaring a milestone complete.
---

# NEXUS Adversarial Review

1. Inspect the exact diff or proposal plus relevant surrounding implementation and tests.
2. Review against the task acceptance criteria and NEXUS architecture invariants.
3. Prioritize correctness defects, boundary violations, determinism issues, security risks, test gaps, RL reward exploits, and performance regressions.
4. Check that claims are supported by tests, metrics, or benchmarks.
5. Look for unnecessary complexity, fragile abstractions, unbounded state growth, stale protocol assumptions, and undocumented behavior.
6. Separate blockers from non-blocking improvements. Avoid style-only comments unless they create maintenance risk.
7. Do not edit the implementation during review unless explicitly asked to switch from review to remediation.

Output findings ordered by severity with file/line evidence, impact, reproduction/reasoning, and suggested correction. Then list residual risks and what was not verified.
