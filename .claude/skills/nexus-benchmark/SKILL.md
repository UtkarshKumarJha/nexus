---
name: nexus-benchmark
description: Establish or run reproducible CPU benchmarks for NEXUS simulation throughput, RL environment throughput, policy inference, memory, or Godot rendering.
---

# NEXUS Benchmark Workflow

1. Clarify the quantity being measured. Keep simulation throughput, episode throughput, policy inference, learner updates, end-to-end training, and graphical FPS separate.
2. Record machine/CPU model, core count, RAM, Fedora version, Python/runtime versions, dependency versions, code revision, seed, environment config, and worker count.
3. Ensure benchmark code excludes one-time startup/JIT warm-up from steady-state timings, but report warm-up cost separately where relevant.
4. Use repeated runs and report median plus spread (and sample count). Avoid timing assertions in ordinary unit tests.
5. Profile before optimization. Identify the hot path and explain whether it is CPU-bound, memory-bound, allocation-bound, or synchronization-bound.
6. Change one major optimization at a time. Re-run correctness tests and the same benchmark configuration.
7. Check determinism and memory use after vectorization, Numba compilation, caching, or parallel execution changes.
8. Do not increase workers blindly; find throughput saturation and memory contention.

Output baseline, method, environment, results, bottleneck, recommended next experiment, and correctness/regression status. Never invent results or extrapolate beyond measured conditions.
