---
paths:
  - "docs/**/*.md"
  - "experiments/**/*"
  - "configs/**/*"
---

# Documentation and Experiment Rules
- Documentation must describe the current implementation, not an aspirational architecture presented as already built.
- Label planned, implemented, experimental, and deprecated behavior clearly.
- Record durable architectural changes in `docs/DECISIONS.md` or an ADR.
- Experiment configs must be explicit and versionable. Keep generated checkpoints, event logs, and large outputs out of Git unless specifically intended.
- Never cherry-pick favorable runs or report one seed as general evidence. Include sample count, seeds, opponent pool, and uncertainty where practical.
- Preserve enough metadata to reproduce an experiment: code revision, config, dependency versions, environment version, seed, and checkpoint identifier.
