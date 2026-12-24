# NEXUS Claude Code Starter Pack

This pack configures Claude Code to work effectively on NEXUS. It contains concise always-on instructions, path-scoped rules, specialist subagents, reusable workflows, a safe starter settings file, and project notes.

## Install on Fedora

1. Extract this archive.
2. Copy the contents of `nexus-claude-starter/` into the root of your NEXUS repository. Merge folders if they already exist; do not overwrite existing project files blindly.
3. Review `.claude/settings.json` and merge its `permissions.deny` entries into your existing project settings if necessary.
4. Merge the contents of `.gitignore.nexus-template` into your repository's `.gitignore`; do not replace a working `.gitignore` wholesale.
5. Start Claude Code from the NEXUS repository root:

   ```bash
   cd /path/to/NEXUS
   claude
   ```

6. In Claude Code, run `/status` to confirm project settings and `/context all` to confirm instruction files loaded. Run `/agents` and `/skills` (or their current equivalents) to inspect discovered specialists and workflows.
7. Ask Claude to audit the existing repository and align these starter instructions with the actual code. Do not ask it to build the whole game in one pass.

## First prompt

```text
Read CLAUDE.md, START_HERE.md, docs/NEXUS_TECHNICAL_NORTH_STAR.md, and docs/DECISION_LOG.md. Inspect the repository and report its current state. Do not implement features yet. Identify conflicts between the repository and these instructions, verify the installed toolchain on Fedora, propose any necessary changes to the architecture, and produce a Milestone 0 plan with testable acceptance criteria. Preserve all existing work.
```

## Recommended workflows

- `/nexus-plan <task>` — turn a goal into a scoped implementation plan.
- `/nexus-implement <task>` — implement a vertical slice with explicit acceptance criteria.
- `/nexus-verify` — run the checks actually supported by the repository and report evidence.
- `/nexus-benchmark` — profile the CPU simulation and identify bottlenecks before optimizing.
- `/nexus-rl-experiment <question>` — design a reproducible RL experiment.
- `/nexus-review` — perform an adversarial quality and architecture review.

## Important

- The pack intentionally does not auto-approve broad shell commands or run tests after every file edit. That would be noisy and potentially unsafe before the real project commands are known.
- Claude instructions are guidance, not hard security enforcement. Review commands before approving them. Keep secrets out of the repository.
- Keep `CLAUDE.md` short. Put subsystem-specific guidance in `.claude/rules/` and repeatable procedures in `.claude/skills/`.
