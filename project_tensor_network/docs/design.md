# Tensor Network Contraction Engine — Engineering Design

Status: approved 2026-12-12 · SDeA course project

## 1. Intent

Build a tensor network contraction engine whose value is **fast algorithms**: choosing a good
contraction order in polynomial time, and executing it with kernels that respect the hardware.
The network size we target is not fixed yet; it will grow as the engine proves itself. That is
why bottlenecks are designed for up front rather than patched later.

### What the project is about

**Tensor networks.** A tensor is a multi-dimensional array; a tensor network is a graph whose
nodes are tensors and whose edges are shared indices that get summed over. *Contracting* the
network means doing all those sums, leaving a number (or a small tensor for the open edges).
The smallest example is a matrix chain `A·B·C`: three tensors, two shared indices.

**Why order matters.** Contraction happens one pair at a time, and the order changes the cost
enormously: `(AB)C` vs `A(BC)` is the textbook matrix-chain problem, solved exactly by
O(n³) dynamic programming because a chain is a line. For a general graph, finding the best
order is NP-hard, and a bad order on a 2D grid can cost billions of times more FLOPs and memory
than a good one. So the engine has two halves:
1. **Planning** (symbolic, cheap): find a good contraction order with polynomial algorithms.
2. **Execution** (numeric, expensive): run the plan as fast as the hardware allows, inside memory.

**What we simulate.** Workloads with a known correct answer, so every result can be checked, and
a size knob, so we can push until the machine runs out:

Presented workloads (in the report / presentation):

| Workload | Network shape | Checked against | What it shows |
|---|---|---|---|
| 1D Ising chain, partition function Z (field h allowed, open or periodic) | chain / ring (easy) | **exact** closed form via transfer-matrix eigenvalues, Z = λ₊ᴺ + λ₋ᴺ (periodic) | naive order explodes, a good order is linear in N; exact matrix-chain DP is the reference |
| 2D Ising model, Z on an L×M lattice | grid / torus (hard, treewidth ≈ min(L, M)) | **exact** Kaufman (1949) formula for finite periodic lattices at h = 0; transfer matrix for small lattices with h ≠ 0 | cost grows like 2^L; how far each orderer and each machine can push L |
| Grover search circuit, amplitudes ⟨x\|C\|0⟩ | irregular, depth-dependent | **exact** sin²((2k+1)θ) at any size; state vector up to ~25 qubits | tensor networks beat the 2ⁿ state vector by orders of magnitude when entanglement is low (see §10) |

Development-only workload (in `dev/bench`, not presented):

| Workload | Network shape | Checked against | What it shows |
|---|---|---|---|
| Random regular graphs with random tensors | expander-like (hardest) | brute force on tiny sizes | stress test for the orderers |

**What we measure and report.**
- Plan quality per algorithm: predicted log2 FLOPs and peak memory, vs network size.
- Planning time per algorithm vs network size (must grow polynomially).
- Execution: time, achieved GFLOP/s and GB/s, time split between permute / GEMM / allocation.
- Cost model check: predicted FLOPs vs measured time.
- Slicing: extra FLOPs paid to fit in memory.
- **The frontier:** the largest instance of each workload that fits on the laptop (and on a big
  machine, if available), and which algorithm got it there.

### Goals
- Polynomial-time ordering algorithms, compared on cost, quality and running time.
- An executor that stays inside a fixed memory budget on an 8 GB machine.
- Measurements that explain *where* time goes (ordering, permute, GEMM, allocation).
- One core library, two builds: **dev** (tests, checks, profiling, notes) and **sim** (fast, silent).

- Scale with the hardware: run fully on the 8 GB laptop, and use more RAM, cores and GPUs
  (Metal locally; CUDA or other on bigger machines) when they are available.

### Non-goals
- Complex numbers and distributed memory (multi-node) for now; the design must not block complex.
- Exact optimal contraction orders (NP-hard).

### Anti-goals (would make it a failure even if it "works")
- Any exponential-time algorithm in the engine itself. (Brute-force code is allowed **only** in
  dev tests, on ≤ 8 tensors, as a correctness/quality oracle — never compiled into sim.)
- Dev checks leaking into the sim build's hot paths.
- The dev and sim builds computing different things.
- Running out of RAM silently (swapping) instead of failing or slicing.
- Depending on hardware that may not be available: everything must work, and every result in the
  report must be reproducible, on the 8 GB laptop with CPU only.

Honest caveat for the report: a good order minimises cost, but contracting a hard network is
still exponential in the network's treewidth. That is a property of the input, not the algorithm.

## 2. Constraints

### Target machines
| Machine | Availability | Notes |
|---|---|---|
| Laptop: Apple Silicon (arm64), 8 GB unified memory, Apple clang 21 | always | baseline; Metal GPU shares the 8 GB |
| Bigger machines: ≥ 128 GB RAM, many cores, maybe GPUs | **may be denied** | probably Linux + GCC/Clang, GPU vendor unknown (likely NVIDIA) |

Consequences:
- Core code is portable C++23: no Apple-only or Linux-only API outside optional backends.
- Compiler flags chosen per platform (`-mcpu=native` on arm64, `-march=native` on x86-64).
- Every hardware-specific piece (Accelerate, Metal, CUDA, threads) is optional and behind an interface.

### General
- C++23, CMake ≥ 4.1. Apple clang has no OpenMP out of the box → threading via our own
  `std::thread` pool, which also works unchanged on Linux.
- Lives in this repo as `project_tensor_network/`, added via `add_subdirectory` in the root
  `CMakeLists.txt`; reuses `common::StopWatch` (`common/timing.hpp`).
- No third-party dependencies in the core. Vendor SDKs (Accelerate, Metal, CUDA) are used only
  by **optional** backends (see 3.4).

### Memory budget
- The budget is never a compile-time constant. It is chosen at startup by a **memory profile**:

  | Profile | Meant for | Budget |
  |---|---|---|
  | `shared` (default) | the laptop, where other programs run too | 50 % of physical RAM |
  | `dedicated` | simulation machines | memory limit − small reserve (max(2 GB, 3 %)) for OS and process overhead |
  | explicit, e.g. `--memory 120G` | anything | exactly that |

  - "Memory limit" = physical RAM, or the job's limit if a scheduler (e.g. SLURM / cgroups) imposes
    a lower one — exceeding that gets the job killed, not swapped.
  - The reserve in `dedicated` is not caution: the OS, the allocator's fragmentation and the
    process itself need some memory, and touching swap would make the run orders of magnitude slower.
  - laptop, `shared`: 4 GB → largest single tensor ≈ budget / 4 = 1 GB = 2^27 doubles
  - 128 GB machine, `dedicated`: ≈ 124 GB → largest single tensor ≈ 31 GB ≈ 2^32 doubles
- A pairwise contraction holds A, B, C and one permute buffer, hence budget / 4.
- GPU memory is a **second budget** (device memory). On Apple Silicon it is the same physical
  memory as the CPU's (unified), so the two budgets must be shared, not added.
- The budget is enforced in two places: ordering algorithms reject/penalise paths whose peak
  intermediate exceeds it, and the executor's allocator refuses to exceed it (then slicing kicks in).

## 3. Architecture — two layers

```
          ┌──────────────────── symbolic layer (no data) ────────────────────┐
network ─▶│ IndexSet bitmasks · cost model (log2) · ordering algorithms      │─▶ ContractionTree
          └──────────────────────────────────────────────────────────────────┘
          ┌──────────────────── numeric layer (data) ────────────────────────┐
tree    ─▶│ slicer · executor · arena allocator · permute kernel · GEMM      │─▶ result tensor
          └──────────────────────────────────────────────────────────────────┘
```

The ordering algorithms **never touch tensor data**. This keeps them cheap enough to run many
times (e.g. local search) and lets us study them on networks far too big to execute.

### 3.1 Symbolic layer
- **Index labels** are dense integers `0..L-1`, each with a dimension. Store `log2(dim)` alongside.
- **`IndexSet`**: fixed-width bitset (`std::bitset<TN_MAX_INDICES>`, default 512 = 8 words).
  Union / intersection / difference are a few word operations; no allocation.
  Exceeding the limit is a compile-time-configurable constant, checked at network build time.
- **Cost model** in log2 space (FLOP counts overflow 64-bit integers quickly):
  - `log2_size(S) = Σ log2(dim_i)` for i in S
  - pairwise contraction of A, B: `log2_flops = log2_size(A ∪ B)`, output `= (A ⊕ B) ∪ open`
  - Combine costs with log-sum-exp when summing over a path.
- Special case: when the network is a chain, the exact O(n³) matrix-chain DP is polynomial and is
  used directly (and serves as an optimality reference for the heuristics on chains).
- **`ContractionTree`**: nodes stored in a `std::vector` (no pointers), leaves = input tensors,
  internal node = pairwise contraction (children ids, IndexSet, log2 cost). Also exportable as an
  SSA path (list of pairs) for the executor.

### 3.2 Ordering algorithms (all polynomial)

| Algorithm | Idea | Time (n tensors, E bonds) |
|---|---|---|
| Naive | left to right, baseline | O(n) |
| Random | random connected pairs, baseline | O(E log E) |
| Greedy | priority queue of connected pairs keyed by `size(out) − size(A) − size(B)`; lazy deletion of stale entries | O(E log E) amortised |
| Min-fill / min-degree | variable-elimination order on the index graph, converted to a contraction tree | O(n · E) |
| Recursive bisection | split the network with Kernighan–Lin / Fiduccia–Mattheyses, recurse; contract each half, then join | O(E log n) per level · O(log n) levels |
| Local improvement | re-optimise subtrees of ≤ k leaves (k fixed, e.g. 6) by exhaustive search; repeat while it helps | O(n · c(k)) per sweep, c(k) constant |

All of them take a peak-memory limit and treat paths over the budget as infeasible (or penalised).

### 3.3 Numeric layer
- **`Tensor`**: shape, labels, row-major strides, data in a buffer from the arena. Element type is
  a template parameter: `double` by default, `float` supported from the start (needed for Metal,
  see 3.4, and halves memory), `std::complex` later.
- **Arena allocator**: 64-byte-aligned buffers, size-class free lists to reuse freed
  intermediates, live-bytes counter checked against the budget. Inputs of a contraction are
  released as soon as it finishes.
- **Pairwise contraction (TTGT)**: permute A and B so that contracted indices are contiguous,
  GEMM, keep the output in the order GEMM produces (lazy output order: the *next* contraction
  decides whether a permute is needed).
  - Skip permutes that are the identity; merge index runs that stay adjacent to lower the rank
    the permute kernel sees.
  - Choose which operand is the GEMM's left/right to minimise the bytes permuted.
- **Permute kernel**: memory-bound; cache-blocked transpose over the two innermost moving
  dimensions.
- **GEMM**: our own cache-blocked kernel (packing + register-tiled micro-kernel) as the default;
  optional Accelerate backend (`TN_USE_ACCELERATE=ON`) to compare against.
- **Executor**: walks the tree in an order that frees memory early; asks the slicer for help when
  the peak would exceed the budget.
- **Slicer**: pick indices to fix ("slice") so that the peak fits the budget; greedy choice of the
  index that most reduces the peak per unit of extra cost; contract each slice and sum. Overhead
  (extra FLOPs) is reported. Slices are independent, so they are also the natural unit of
  parallel work (threads now, several GPUs or machines later).

### 3.4 Backends (hardware abstraction)
The executor talks to a small `Backend` interface; nothing above it knows which hardware runs.

```
Backend: allocate / free (device memory, own budget) · copy to/from host
         permute(tensor, order) · gemm(A, B, C) · synchronize
```

| Backend | Where | Status | Notes |
|---|---|---|---|
| `cpu` | everywhere | core, built first | own blocked GEMM + permute; single thread |
| `cpu-threads` | everywhere | core | `std::thread` pool; split GEMM blocks and independent slices |
| `accelerate` | macOS | optional | Apple BLAS, for comparison with our GEMM |
| `metal` | Apple Silicon | optional, later | **Metal GPUs have no `double`** → `float` only; unified memory means no host↔device copies |
| `cuda` | bigger machines | optional, only if access is granted | `double` fine on datacenter GPUs; device memory separate → transfers must be counted in the cost |

- Backends are chosen at runtime among those compiled in (CMake options `TN_WITH_ACCELERATE`,
  `TN_WITH_METAL`, `TN_WITH_CUDA`, all off by default), so the default build needs nothing extra.
- The ordering layer can take a per-backend cost hint (e.g. GPU transfer cost) but stays
  data-free and polynomial.
- Every backend is tested against the `cpu` backend in the dev build (tolerances widen for `float`).

## 4. One core, two builds

| | dev build | sim build |
|---|---|---|
| CMake preset | `tn-dev` (Debug) | `tn-sim` (Release) |
| Flags | `-O1 -g -fsanitize=address,undefined` | `-O3 -mcpu=native -DNDEBUG` |
| `TN_DEV` macro | defined | not defined |
| `TN_ASSERT(cond)` / invariant checks | active | compile to nothing |
| `TN_PROFILE_SCOPE(name)` counters | active | compile to nothing |
| Targets built | core, tests, benchmarks, sim | core, sim only |

- The core source is identical in both builds; only macros differ. Checks are written so they have
  no side effects, so removing them cannot change results.
- A dev-vs-sim consistency test runs the same network through both builds and compares outputs.
- Developer notes (this file, decision log, profiling findings) live under `docs/`; nothing in
  `sim/` prints debug output.

### Folder layout
```
project_tensor_network/
  CMakeLists.txt
  core/            # the library: include/tn/*.hpp, src/*.cpp
  sim/             # simulation executable (sim build entry point)
  dev/
    tests/         # CTest executables (assert style, like ex_binary_search_trees)
    bench/         # benchmarks + plot scripts
  docs/            # design.md, decisions.md, profiling notes
```
Root gets `CMakePresets.json` with `tn-dev` and `tn-sim` (CLion picks presets up).

## 5. Profiling, from day one
Every stage is timed with `common::StopWatch` in the dev build: ordering time, permute time and
bytes, GEMM time and FLOPs, allocation count, peak live bytes. Derived numbers:
- achieved GFLOP/s of GEMM, achieved GB/s of permute (compare with machine peak),
- predicted cost (cost model) vs measured time — validates that the cost model is worth optimising.

Rule: no optimisation is merged without a before/after measurement.

## 6. Correctness strategy (dev build only)
- Brute-force nested-loop contraction as the oracle for TTGT on small random tensors.
- Every ordering algorithm must give the same final tensor on the same network.
- Brute-force best order on ≤ 8 tensors to measure how far each heuristic is from optimal.
- Invariant checks: tree covers every input exactly once, IndexSets consistent, live bytes ≤ budget.
- Sanity rule for benchmarks: if every sample shows the same winner or identical numbers, check the
  metric and code before believing it.

## 7. Approaches considered

**Two builds.**
- *Chosen:* one core, compile-time switches, separate dev/sim targets. Fixes land in both; the two
  builds cannot drift apart.
- *Rejected:* two separate source trees — easier to read but they drift.

**Ordering.**
- *Chosen:* polynomial heuristics (greedy, min-fill, recursive bisection, local improvement).
- *Rejected:* exact dynamic programming over subsets (O(3^n)) — exponential, against the course's
  aim; kept only as a ≤ 8-tensor oracle in tests.

**GEMM.**
- *Chosen:* own blocked kernel + optional Accelerate for comparison.
- *Rejected:* naive triple loop (50–100× slower; would hide every other effect).

**Hardware scaling.**
- *Chosen:* backend interface + runtime memory budget; laptop CPU is the guaranteed baseline,
  threads/GPUs/big machines are additive.
- *Rejected:* designing around a big machine or a GPU from the start — access may be denied, and
  the project would be stuck.

## 8. Milestones
1. Build skeleton: folders, presets, `TN_ASSERT`/`TN_PROFILE_SCOPE`, empty test passing in both builds.
2. Symbolic layer: IndexSet, network, cost model, ContractionTree + naive/random ordering.
3. Numeric layer: Tensor, arena, permute, own GEMM, TTGT + oracle tests; first profile.
4. Greedy ordering; executor end to end; generators for 1D Ising, 2D Ising, circuits and the
   random-regular stress test, with their reference solvers (exact formulas, state vector) in `dev/`.
5. Min-fill and recursive bisection; benchmark vs greedy.
6. Slicing under the memory budget.
7. Local improvement; Accelerate comparison; report plots and readme.
8. Thread pool backend (GEMM blocks + parallel slices).
9. Optional: Metal backend (`float`) on the laptop.
10. Optional, only with access: run on a bigger machine; CUDA backend if it has NVIDIA GPUs.

Milestones 1–7 are the complete project on the laptop alone; 8–10 extend it.

## 9. Left to the builder
- Exact blocking sizes for GEMM/permute (tune by measurement).
- Thread count and work-splitting granularity (tune by measurement).
- Greedy score variants and tie-breaking.
- Network input format for the sim executable beyond built-in generators.

## 10. Quantum circuit: Grover search (decided 2026-12-12)
Aim of the circuit workload: show where tensor networks are **better** than the direct
state-vector simulation, not where they fail (so no "quantum supremacy" circuits).

- Grover's state always lives in a 2-dimensional subspace (uniform superposition and the marked
  item), so it has very little entanglement: as a tensor network it needs only bond dimension 2,
  while the state vector needs 2^n numbers (n = 40 qubits: 16 TB in `double`).
- Real gates only (H, X, multi-controlled Z), so `double` is enough.
- Exact answer: after k iterations the marked item has probability sin²((2k+1)θ), sin θ = 2^(-n/2).
- The multi-controlled Z is written as a chain of small tensors (bond dimension 2), not as a
  2^n × 2^n matrix and not decomposed into thousands of Toffoli gates.
- Optimal k ≈ (π/4)·2^(n/2) grows exponentially: this is the algorithm itself (a quantum computer
  needs those iterations too), not our simulation. Each iteration costs us polynomially.
- Size: one iteration is ~5n tensors, so the full network has ~4 million tensors at n = 30 and
  ~10^8 at n = 40. Planning the whole network at once stops scaling somewhere in between; since
  every iteration is identical, the planner can plan one iteration and repeat it. Both are measured.
