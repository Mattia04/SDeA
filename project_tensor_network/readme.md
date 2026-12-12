# Tensor network contraction engine

SDeA course project: a tensor network contraction engine built around **fast, polynomial-time
algorithms** — choosing a good contraction order and executing it efficiently within a memory
budget. The full engineering design is in [docs/design.md](docs/design.md); decisions are logged
in [docs/decisions.md](docs/decisions.md).

## Three builds of the same code

| Preset | Purpose | What is on |
|---|---|---|
| `tn-dev` | correctness | `TN_ASSERT` checks, sanitizers, tests |
| `tn-profile` | finding bottlenecks | sim optimisation + timers (`TN_PROFILE_SCOPE`) |
| `tn-sim` | real simulations | full optimisation, nothing else |

Timings are only meaningful in `tn-profile`: the dev build's checks slow every part down by a
different amount.

```sh
# dev: build and run the tests
cmake --preset tn-dev && cmake --build --preset tn-dev && ctest --preset tn-dev

# profile / sim
cmake --preset tn-profile && cmake --build --preset tn-profile
cmake --preset tn-sim && cmake --build --preset tn-sim
build/tn-sim/project_tensor_network/tn_sim --version
```

Configuring without a preset (CLion's default `cmake-build-debug`) gives the dev build for
`Debug` and the sim build otherwise; override with `-DTN_BUILD_MODE=dev|profile|sim`.

## Python tools

The Python side (profiling reports, plots, later reference solvers) runs in a
[uv](https://docs.astral.sh/uv/) environment defined by `pyproject.toml` (locked in `uv.lock`):

```sh
cd project_tensor_network && uv sync      # once, and after dependency changes
uv add <package>                           # add a dependency
```

## Profiling

Profiling uses the `tn-profile` build. Put `TN_PROFILE_SCOPE("name");` at the top of a block
that does a whole operation (a contraction, a GEMM call, a planning run); it compiles to nothing
in the other builds.

```sh
cmake --build --preset tn-profile
build/tn-profile/project_tensor_network/tn_sim --profile-out runs/my-run
uv run --project project_tensor_network python project_tensor_network/dev/profiling/report.py runs/my-run
```

This writes `runs/my-run/report/report.md` (ranked hotspots) and `time_breakdown.png` (where the
time goes). Times are *self* times: a scope's time minus the scopes nested inside it, so shares
add up to 100 %. Later milestones add the roofline chart, cost-model check, memory timeline and
bottleneck feedback.

## Layout

```
core/       the engine (include/tn/*.hpp, src/*.cpp)
sim/        tn_sim, the simulation executable
dev/tests   tests (dev build only)
dev/bench   benchmarks
dev/profiling  profiling report generator
docs/       design, decisions, plans
```
