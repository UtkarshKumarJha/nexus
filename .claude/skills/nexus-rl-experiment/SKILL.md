---
name: nexus-rl-experiment
description: Design, implement, or analyze a reproducible reinforcement-learning experiment for NEXUS, including baselines, reward hypotheses, self-play, and held-out evaluation.
---

# NEXUS RL Experiment Workflow

1. State the research question as a falsifiable hypothesis.
2. Inspect the current environment, API, reward components, policy, training config, and evaluation harness.
3. Define baseline policies (random, scripted, previous checkpoint, or simple heuristic) appropriate to the question.
4. Specify training seeds, validation seeds, held-out test seeds, opponent pool, episode budget, and compute budget.
5. Define primary and secondary metrics before running: win rate, confidence interval or uncertainty, objective progress, deaths, damage, match duration, resource/ability efficiency, and throughput as relevant.
6. Keep reward components separately logged. Check for reward hacking and undesirable strategies.
7. Change one experimental factor at a time where practical. Record config, code revision, dependencies, environment version, seed, checkpoint, and run metadata.
8. Compare against baselines on the same held-out evaluation protocol. Do not tune on held-out test results.
9. Distinguish evidence from interpretation. Report negative or inconclusive results honestly.

For multi-agent work, consider parameter sharing, centralized training with decentralized execution, opponent diversity, league-based self-play, and non-stationarity. Add complexity only when the current baseline demonstrates a need.
