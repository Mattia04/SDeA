# Decision log

Newest last. Each entry: date — decision — why.

- 2026-12-04 — Project topic: tensor network contraction engine — fits a data structures and
  algorithms course (graphs, heaps, partitioning, local search) better than physics-first options.
- 2026-12-12 — Design phase before code — the work is performance-bound; bottlenecks (memory,
  GEMM, transposes, ordering cost, FLOP overflow) are designed for up front.
- 2026-12-12 — No exponential-time algorithms in the engine — the course is about building fast
  algorithms. Exact search over orders is kept only as a ≤ 8-tensor oracle in tests.
- 2026-12-12 — One core, two builds (dev, sim) — fixes land everywhere; builds cannot drift apart.
- 2026-12-12 — The 8 GB laptop with CPU only is the guaranteed baseline — access to bigger
  machines (≥ 128 GB, GPUs) may be denied. Threads, Metal, CUDA are optional backends.
- 2026-12-12 — Memory profiles: `shared` (50 % of RAM) on the laptop, `dedicated` (all but a small
  reserve) on simulation machines, or an explicit amount.
- 2026-12-12 — Presented simulations: 1D Ising (exact), 2D Ising (exact Kaufman formula at h = 0),
  Grover search (exact formula). Random-regular stress test is development-only.
- 2026-12-12 — No "quantum supremacy" circuits — the project shows where tensor networks shine.
- 2026-12-12 — Third build, profile — dev timings are distorted by a different factor per piece of
  code, so timings come from a build compiled exactly like sim, with only timers added.
  `common::StopWatch` overhead (~1 µs) is negligible for scopes around whole operations.
- 2026-12-12 — Profiling produces generated charts and written bottleneck feedback, not raw numbers.
- 2026-12-12 — Mattia writes the engine code (core/) himself, line by line; Claude explains,
  proposes interfaces and tests, and reviews. Claude writes the infrastructure (design.md §8b).
- 2026-12-12 — Build presets target only tensor network targets and the test preset runs only
  `test_*` — other exercises in this repository cannot break the tensor network build.
- 2026-12-12 — Allowed libraries: BLAS/LAPACK; Armadillo only if strictly needed and sparingly.
  Open: whether BLAS becomes the default GEMM instead of our own kernel.
- 2026-12-12 — Python tools run in a uv environment (pyproject.toml + uv.lock in project_tensor_network) — reproducible dependencies instead of whatever python3 is on PATH.
