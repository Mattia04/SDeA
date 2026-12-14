# Tensor network contraction engine

SDeA course project: a tensor network contraction engine built around **fast, polynomial-time
algorithms** — choosing a good contraction order and executing it efficiently within a memory
budget. The full engineering design is in [docs/design.md](docs/design.md); decisions are logged
in [docs/decisions.md](docs/decisions.md).

## Three builds of the same code

| Preset | Purpose | What is on |
|---|---|---|
| `tn-dev` | correctness | `TN_ASSERT` checks, sanitizers, bounds-checked standard library, strict warnings, tests |
| `tn-profile` | finding bottlenecks | sim optimisation + timers (`TN_PROFILE_SCOPE`) |
| `tn-sim` | real simulations | full optimisation (frame pointers kept for profilers), nothing else |

Timings are only meaningful in `tn-profile`: the dev build's checks slow every part down by a
different amount.

CLion has four run configurations, shared in the repository's `.run/` folder:

| Run configuration | Builds | Then runs |
|---|---|---|
| `TN build all` | `tn_buildall`: all three builds, every test, the style checks | nothing |
| `TN dev` | the `tn_dev` executable only | `tn_dev` |
| `TN profile` | the profile build (`tn_profile` target) | `tn_profile` |
| `TN sim` | the sim build (`tn_sim` target) | `tn_sim` |

The programs run from `project_tensor_network/`, so the profile build writes `profiles/` here.

Behind them are five CMake targets. They exist in any dev build: CLion's default `Debug` profile
or the `tn-dev` preset.

| Target | What it does |
|---|---|
| `tn_dev` | builds the dev build: core, the `tn_dev` executable and the test programs |
| `tn_tests` | builds the test programs and runs every test |
| `tn_profile` | configures and builds the profile build: the `tn_profile` executable |
| `tn_sim` | configures and builds the sim build: the `tn_sim` executable |
| `tn_buildall` | all of the above, then the C++ and Python style checks |

Run `tn_buildall` before committing: code that only one build compiles (the profile-only parts of
the program) is compiled by it every time. From the command line:

```sh
cmake --preset tn-dev                          # once: configure the dev build
cmake --build build/tn-dev --target tn_tests   # any of the five targets
cmake --build --preset tn-buildall             # everything
build/tn-sim/bin/tn_sim --version
```

Each build has one executable, named after it and placed in its `bin/` folder:
`build/tn-dev/bin/tn_dev`, `build/tn-profile/bin/tn_profile`, `build/tn-sim/bin/tn_sim`. All three
come from `sim/main.cpp` (CMake target `tn_program`).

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
build/tn-profile/bin/tn_profile                    # writes profiles/<date>_<time>/profile.csv
uv run --project project_tensor_network python project_tensor_network/dev/profiling/report.py profiles/<date>_<time>
```

The profile build always writes its timings: by default to a new `profiles/<date>_<time>/` folder in
the current directory (the path is printed), or to `--profile-out <dir>` if given. The report goes
to `<dir>/report/report.pdf`: what uses the time, how (own work or nested scopes,
time per call and its spread) and how many calls, plus a table of all scopes. The report never
looks at scope names, so you can name scopes freely: its checks read only the numbers (one scope
dominating the run, scopes timed so finely that the ~1 µs timer distorts them, very uneven calls).
The same findings are in `report.md`, and each chart is also saved as a PNG. Times are *self* times:
a scope's time minus the scopes nested inside it, so shares add up to 100 %. Thresholds for the
checks are in `THRESHOLDS` at the top of `report.py`.

To see an example without running the engine, use the dummy profile:

```sh
cd project_tensor_network
uv run python dev/profiling/report.py dev/profiling/fixtures/dummy_run   # writes .../dummy_run/report/
```

All generated documents share one visual style, defined in `dev/style/tn_style.py`.

## Coding style

One convention per language, written down in [docs/style.md](docs/style.md) and enforced by
tools: `.clang-format` for C++ (the style already used in this repository) and Ruff for Python
(PEP 8). `tn_buildall` checks both; to fix the formatting:

```sh
cd project_tensor_network
uv run clang-format -i $(git ls-files '*.cpp' '*.hpp')
uv run ruff format . && uv run ruff check .
```

## Layout

```
core/       the engine (include/tn/*.hpp, src/*.cpp)
sim/        main.cpp, the program (tn_dev / tn_profile / tn_sim)
dev/tests   tests (dev build only)
dev/bench   benchmarks
dev/profiling  profiling report generator
docs/       design, decisions, plans
```
