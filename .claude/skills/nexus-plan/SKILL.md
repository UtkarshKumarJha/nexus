---
name: nexus-plan
description: Create a scoped, testable implementation plan for a NEXUS feature, bug, refactor, or milestone before editing code.
---

# NEXUS Planning Workflow

Given the requested task:
1. Inspect the repository and relevant code, tests, documentation, Git status, and current milestone.
2. Restate the desired outcome and distinguish confirmed requirements from assumptions.
3. Identify the smallest complete vertical slice. Avoid planning future stages unless they affect the current interfaces.
4. Trace affected architecture boundaries: simulation, environment, agents/training, backend, Godot client, analytics.
5. Compare alternatives for consequential choices; include simplicity, performance, correctness, and reversibility.
6. Define exact acceptance criteria and tests before implementation.
7. Identify dependencies, risks, migration/compatibility issues, and unknowns.
8. Break work into ordered tasks with likely files/modules. Do not invent file paths; verify them.
9. Recommend specialist subagents only for independent work. Keep overlapping edits under one owner.

Output: goal, assumptions, design, task sequence, tests/acceptance criteria, risks, and out-of-scope items. Do not edit files unless the user explicitly asks you to continue into implementation.
