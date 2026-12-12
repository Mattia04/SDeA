# Milestone 1 — Build Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One core library that builds in three configurations (dev, profile, sim), with the
check macro, the timer macro, CSV export of timings and a first generated profiling report
(chart + hotspot feedback), before any algorithm exists.

**Architecture:** `project_tensor_network/` is added to the existing root CMake project. A CMake
cache variable `TN_BUILD_MODE` (`dev|profile|sim`) sets two independent switches: `TN_CHECKS`
(dev) and `TN_PROFILE` (profile). Timers reuse `common::StopWatch` and track nesting so the report
can use *self* time. A Python script turns the CSV into charts and `report.md`.

**Tech Stack:** C++23, CMake 4.5 (Unix Makefiles — no Ninja installed), Apple clang 21, CTest,
Python 3 + matplotlib 3.10 + numpy 2.3 (installed).

**Spec:** `project_tensor_network/docs/design.md` (§4 "One core, three builds", §5 "Profiling", §8 milestone 1)

## Global Constraints
- C++23, CMake ≥ 4.1, no third-party dependencies in the core.
- Core is portable C++: no Apple-only or Linux-only API outside optional backends.
- dev flags: `-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, defines `TN_CHECKS`.
- profile flags: identical to sim, defines `TN_PROFILE`.
- sim flags: `-O3 -g -DNDEBUG` + `-mcpu=native` on arm64/aarch64, `-march=native` on x86-64.
- Targets: dev → core, tests, sim · profile → core, sim · sim → core, sim. No tests outside dev.
- No configure preset given: `CMAKE_BUILD_TYPE=Debug` → `dev`, otherwise `sim`.
- Checks have no side effects; removing them cannot change results.
- Timers wrap whole operations only (StopWatch costs ~1 µs per scope).
- C++ tests are plain CTest executables using `assert`, like `ex_binary_search_trees`.
- Python scripts run with `MPLCONFIGDIR` set to a writable dir (`$TMPDIR` in the sandbox) and the `Agg` backend.

## Review Focus
1. Nested scopes would double-count in the time breakdown (a parent's total includes its
   children) → report uses self time = total − time of directly nested scopes;
   `test_profile_self_time` and `test_report.py::shares_sum_to_100`.
2. Recursive scopes with the same name must not corrupt timing (StopWatch ignores a second
   `start`; an inner `stop` would end the outer interval) → only the outermost scope of a name
   times; `test_profile_recursive`.
3. Configuring without presets (CLion default `cmake-build-debug`) must give the dev build →
   Task 1 verification step.
4. A failing `TN_ASSERT` must stop the program with file, line and message → `test_assert_fires` (`WILL_FAIL`).
5. An empty or missing profile CSV (e.g. a run with nothing timed) must give a clear message, not
   a Python traceback → `test_report.py::empty_csv`.

Known limit (not this milestone): the timer registry is single-threaded; milestone 8 (threads)
revisits it. Counters (FLOPs, bytes) arrive with the kernels in milestone 3.

---

## File Structure
```
CMakeLists.txt                              modify: add_subdirectory(project_tensor_network)
CMakePresets.json                           create: tn-dev, tn-profile, tn-sim
.gitignore                                  modify: add build/
common/timing.hpp                           modify: add StopWatch::count()
project_tensor_network/
  CMakeLists.txt                            create: TN_BUILD_MODE, flags, targets
  readme.md                                 create: build/run/profile instructions
  docs/decisions.md                         create: decision log
  core/include/tn/build_info.hpp            create
  core/src/build_info.cpp                   create
  core/include/tn/assert.hpp                create: TN_ASSERT
  core/include/tn/profile.hpp               create: Registry, ScopedTimer, TN_PROFILE_SCOPE
  core/src/profile.cpp                      create (dev + profile builds)
  sim/main.cpp                              create: tn_sim
  dev/tests/CMakeLists.txt                  create: tn_add_test()
  dev/tests/test_build_info.cpp             create
  dev/tests/test_assert.cpp                 create
  dev/tests/test_assert_fires.cpp           create
  dev/tests/test_profile.cpp                create
  dev/profiling/report.py                   create: CSV → charts + report.md
  dev/profiling/test_report.py              create
  dev/profiling/fixtures/nested/profile.csv create
```

---

### Task 1: Three builds with a smoke test

**Files:**
- Create: `CMakePresets.json`, `project_tensor_network/CMakeLists.txt`, `core/include/tn/build_info.hpp`,
  `core/src/build_info.cpp`, `sim/main.cpp`, `dev/tests/CMakeLists.txt`, `dev/tests/test_build_info.cpp`,
  `project_tensor_network/readme.md`, `project_tensor_network/docs/decisions.md`
- Modify: root `CMakeLists.txt`, `.gitignore`

**Interfaces:**
- Produces: CMake target `tn_core` (STATIC, include dir `core/include`, links `common` PUBLIC, mode
  flags/definitions PUBLIC); executable `tn_sim`; function `tn_add_test(name)` in
  `dev/tests/CMakeLists.txt` (builds `<name>.cpp`, links `tn_core`, `add_test`).
- Produces in `tn/build_info.hpp`:
  `enum class BuildMode { dev, profile, sim };`
  `constexpr BuildMode build_mode;` (from `TN_CHECKS` / `TN_PROFILE`)
  `constexpr bool checks_enabled;` `constexpr bool profiling_enabled;`
  `std::string_view build_mode_name() noexcept;` → `"dev"`, `"profile"`, `"sim"`.

- [ ] **Step 1: Write the failing test** `dev/tests/test_build_info.cpp`

```cpp
#include <cassert>
#include "tn/build_info.hpp"
int main() {
    static_assert(tn::build_mode == tn::BuildMode::dev, "tests are only built in dev");
    static_assert(tn::checks_enabled && !tn::profiling_enabled);
    assert(tn::build_mode_name() == "dev");
}
```

- [ ] **Step 2: Wire CMake**
  - Root `CMakeLists.txt`: append `add_subdirectory(project_tensor_network)`. `.gitignore`: add `build/`.
  - `project_tensor_network/CMakeLists.txt`:
    - `TN_BUILD_MODE` cache STRING, `STRINGS dev profile sim`; default from build type (Global Constraints); `FATAL_ERROR` on any other value.
    - `tn_core` from `core/src/build_info.cpp` (+ `core/src/profile.cpp` in dev and profile, added in Task 3).
    - Flags/definitions per mode from Global Constraints, PUBLIC on `tn_core`; arch flag chosen from `CMAKE_SYSTEM_PROCESSOR` (`arm64|aarch64`, `x86_64|AMD64`).
    - `add_executable(tn_sim sim/main.cpp)` linking `tn_core`.
    - `if(TN_BUILD_MODE STREQUAL "dev") add_subdirectory(dev/tests) endif()`.
  - `CMakePresets.json` (version 6): configure presets `tn-dev` (Debug, `dev`), `tn-profile`
    (Release, `profile`), `tn-sim` (Release, `sim`), `binaryDir` `${sourceDir}/build/${presetName}`;
    a build preset for each; test preset `tn-dev` with `output.outputOnFailure: true`.
  - `sim/main.cpp`: `--version` prints `tn_sim (<build_mode_name()>)`; otherwise returns 0.

- [ ] **Step 3: Run test to verify it fails**

Run: `cmake --preset tn-dev && cmake --build --preset tn-dev`
Expected: compile error — `tn/build_info.hpp` not found.

- [ ] **Step 4: Implement `tn/build_info.hpp` / `build_info.cpp`**

- [ ] **Step 5: Verify all builds**

Run: `cmake --build --preset tn-dev && ctest --preset tn-dev`
Expected: `100% tests passed, 0 tests failed out of 1`.

Run, for P in `profile` and `sim`: `cmake --preset tn-$P && cmake --build --preset tn-$P && build/tn-$P/project_tensor_network/tn_sim --version && ctest --test-dir build/tn-$P`
Expected: prints `tn_sim (profile)` / `tn_sim (sim)`; `No tests were found!!!`.

Run (Review Focus 3): `cmake -S . -B $TMPDIR/tn-nopreset -DCMAKE_BUILD_TYPE=Debug && grep TN_BUILD_MODE: $TMPDIR/tn-nopreset/CMakeCache.txt && cmake --build $TMPDIR/tn-nopreset --target ex_binary_search_trees`
Expected: `TN_BUILD_MODE:STRING=dev`; the BST exercise still builds.

- [ ] **Step 6: Docs** — `readme.md`: what the folder is (link to `docs/design.md`), the three
  builds and the commands above. `docs/decisions.md`: dated entries for decisions so far
  (polynomial only, one core/three builds and why profile exists, memory profiles, workloads incl.
  Grover, no supremacy circuit, generated profiling reports).

- [ ] **Step 7: Commit**

```bash
git add CMakeLists.txt CMakePresets.json .gitignore project_tensor_network
git commit -m "Add tensor network build skeleton with dev, profile and sim presets"
```

---

### Task 2: `TN_ASSERT`

**Files:**
- Create: `core/include/tn/assert.hpp`, `dev/tests/test_assert.cpp`, `dev/tests/test_assert_fires.cpp`
- Modify: `dev/tests/CMakeLists.txt`

**Interfaces:**
- Produces macro `TN_ASSERT(cond, msg)` (`msg` a string literal):
  - `TN_CHECKS` defined: evaluates `cond` once; if false prints
    `TN_ASSERT failed: <cond> — <msg> at <file>:<line>` to `stderr`, then `std::abort()`.
  - otherwise: `((void)sizeof(cond))` — not evaluated, no warnings, no strings in the binary.

- [ ] **Step 1: Write the failing tests**

```cpp
// test_assert.cpp
#include <cassert>
#include "tn/assert.hpp"
int main() {
    int n = 0;
    TN_ASSERT((++n, true), "side effect counter");
    assert(n == 1);                 // evaluated exactly once in dev
    TN_ASSERT(1 + 1 == 2, "arithmetic");
}
```

```cpp
// test_assert_fires.cpp — must abort
#include "tn/assert.hpp"
int main() { TN_ASSERT(false, "expected failure"); return 0; }
```

`dev/tests/CMakeLists.txt`: `tn_add_test(test_assert)`, `tn_add_test(test_assert_fires)`,
`set_tests_properties(test_assert_fires PROPERTIES WILL_FAIL TRUE)`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cmake --build --preset tn-dev`
Expected: compile error — `tn/assert.hpp` not found.

- [ ] **Step 3: Implement `tn/assert.hpp`**

- [ ] **Step 4: Run tests and check sim**

Run: `cmake --build --preset tn-dev && ctest --preset tn-dev`
Expected: 3/3 passed.

Run: `cmake --build --preset tn-sim && strings build/tn-sim/project_tensor_network/tn_sim | grep -c "TN_ASSERT failed"`
Expected: `0`. (Re-run in every later milestone.)

- [ ] **Step 5: Commit**

```bash
git add project_tensor_network
git commit -m "Add TN_ASSERT dev-only check macro"
```

---

### Task 3: Timers, nesting and CSV export

**Files:**
- Modify: `common/timing.hpp` (add `[[nodiscard]] std::size_t count() const { return n_intervals_; }`, doc comment in the file's style)
- Create: `core/include/tn/profile.hpp`, `core/src/profile.cpp`, `dev/tests/test_profile.cpp`
- Modify: `project_tensor_network/CMakeLists.txt` (`profile.cpp` in dev and profile), `dev/tests/CMakeLists.txt`, `sim/main.cpp`

**Interfaces:**
- Consumes: `common::StopWatch` (`start`, `stop`, `reset`, `elapsed`, `elapsed_now`, `get_average`, `get_stddev`, new `count`).
- Produces (`namespace tn::profile`, compiled in dev and profile builds):
  - `struct Entry { std::string name; common::StopWatch watch; int depth = 0; double child_seconds = 0; const Entry* parent = nullptr; };`
    `parent` = the scope active the first time this entry was entered (`nullptr` = top level).
  - `class Registry` — `static Registry& instance();` `Entry& entry(std::string_view name);`
    `std::size_t count(std::string_view) const;` `double total_seconds(std::string_view) const;`
    `double self_seconds(std::string_view) const;` (total − child_seconds; all three return 0 for unknown names)
    `void reset();` (resets watches and child time, never erases entries) `void write_csv(std::ostream&) const;`
    Internals: `std::map<std::string, Entry, std::less<>>` (stable references) and a stack of active entries.
  - `class ScopedTimer` — `explicit ScopedTimer(Entry&) noexcept;` destructor; non-copyable, non-movable.
    - Constructor: if `depth++ == 0` → set `parent` if unset (stack top), push, `watch.start()`.
    - Destructor: if `--depth == 0` → `dt = watch.elapsed_now()`, `watch.stop()`, pop, and add `dt` to the
      new stack top's `child_seconds` (if any).
  - CSV format (header + one row per entry, sorted by name):
    `scope,parent,count,total_s,self_s,mean_s,stddev_s` (`parent` empty for top level).
- Produces macro `TN_PROFILE_SCOPE(name)`:
  - `TN_PROFILE` defined: a function-local `static Entry&` from `Registry::instance().entry(name)` plus
    a `ScopedTimer` on it, variable names made unique with `__LINE__` via token-paste helpers.
  - otherwise: `((void)0)`.
  - `test_profile` defines `TN_PROFILE` privately so the dev test suite can exercise the timers.
- Produces in `tn_sim` (profile build only): option `--profile-out <dir>` writes `<dir>/profile.csv`
  at exit (creating `<dir>`); a top-level scope `"tn_sim"` wraps `main`'s work.

- [ ] **Step 1: Write the failing tests** `dev/tests/test_profile.cpp`

```cpp
using tn::profile::Registry;
void work() { TN_PROFILE_SCOPE("work"); }
void recurse(int d) { TN_PROFILE_SCOPE("recurse"); if (d > 0) recurse(d - 1); }
void spin(double s) { common::StopWatch w; w.start(); while (w.elapsed_now() < s) {} }

void test_counts() {
    Registry::instance().reset(); work(); work();
    assert(Registry::instance().count("work") == 2);
    assert(Registry::instance().count("unknown") == 0);
}
void test_profile_recursive() {                         // Review Focus 2
    Registry::instance().reset(); recurse(3);
    assert(Registry::instance().count("recurse") == 1);
}
void test_profile_self_time() {                         // Review Focus 1
    Registry::instance().reset();
    { TN_PROFILE_SCOPE("outer"); spin(0.002); { TN_PROFILE_SCOPE("inner"); spin(0.010); } }
    auto& r = Registry::instance();
    assert(r.self_seconds("inner") == r.total_seconds("inner"));
    assert(std::abs(r.self_seconds("outer") - (r.total_seconds("outer") - r.total_seconds("inner"))) < 1e-9);
    assert(r.self_seconds("outer") < r.self_seconds("inner"));
}
void test_two_in_scope() {
    Registry::instance().reset();
    { TN_PROFILE_SCOPE("a");
      TN_PROFILE_SCOPE("b"); }
    assert(Registry::instance().count("a") == 1 && Registry::instance().count("b") == 1);
}
void test_reset_keeps_entries() {
    work(); Registry::instance().reset();
    assert(Registry::instance().count("work") == 0);
    work(); assert(Registry::instance().count("work") == 1);
}
void test_csv() {
    Registry::instance().reset();
    { TN_PROFILE_SCOPE("outer"); { TN_PROFILE_SCOPE("inner"); } }
    std::ostringstream out; Registry::instance().write_csv(out);
    const auto s = out.str();
    assert(s.starts_with("scope,parent,count,total_s,self_s,mean_s,stddev_s\n"));
    assert(s.find("\ninner,outer,1,") != std::string::npos);
    assert(s.find("\nouter,,1,") != std::string::npos);
}
int main() { test_counts(); test_profile_recursive(); test_profile_self_time();
             test_two_in_scope(); test_reset_keeps_entries(); test_csv(); }
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cmake --build --preset tn-dev`
Expected: compile error — `tn/profile.hpp` not found.

- [ ] **Step 3: Implement** `StopWatch::count()`, `tn/profile.hpp`, `core/src/profile.cpp`, `--profile-out` in `sim/main.cpp`.

- [ ] **Step 4: Verify**

Run: `cmake --build --preset tn-dev && ctest --preset tn-dev`
Expected: 4/4 passed, no sanitizer reports.

Run: `cmake --build --preset tn-profile && build/tn-profile/project_tensor_network/tn_sim --profile-out $TMPDIR/tn-prof && cat $TMPDIR/tn-prof/profile.csv`
Expected: header plus a `tn_sim,,1,...` row.

Run: `cmake --build --preset tn-sim && build/tn-sim/project_tensor_network/tn_sim --profile-out $TMPDIR/x; ls $TMPDIR/x`
Expected: sim rejects or ignores the option (prints nothing, writes nothing) — no profiling code in sim.

- [ ] **Step 5: Commit**

```bash
git add common/timing.hpp project_tensor_network
git commit -m "Add profile-build timers with self time and CSV export"
```

---

### Task 4: Generated profiling report (first version)

**Files:**
- Create: `dev/profiling/report.py`, `dev/profiling/test_report.py`, `dev/profiling/fixtures/nested/profile.csv`
- Modify: `project_tensor_network/readme.md` (how to profile), `dev/tests/CMakeLists.txt` (register the Python test)

**Interfaces:**
- Consumes: the CSV format from Task 3.
- Produces: `python3 dev/profiling/report.py <dir>` → reads `<dir>/profile.csv`, writes
  `<dir>/report/time_breakdown.png` and `<dir>/report/report.md`; exit code 0, or 1 with a one-line
  message on stderr when the CSV is missing or has no rows.
  - `THRESHOLDS = {"hotspot_cumulative_share": 0.80}` at the top of the script (later milestones add
    permute/allocation/roofline rules to this table).
  - Time breakdown: horizontal bar chart of **self** time per scope, sorted descending, labelled
    with % of total (total = sum of self times).
  - `report.md`: run summary (total time, number of scopes) and "Hotspots": the smallest set of scopes,
    ranked by self time, whose cumulative share reaches the threshold, each with seconds, % share and call count.
  - Functions importable for tests: `load_profile(path) -> list[dict]`, `self_shares(rows) -> list[tuple[str, float]]`
    (sorted descending, sums to 1), `hotspots(rows, cumulative) -> list[str]`.
- Fixture `nested/profile.csv`: `run` (top level, total 10 s, self 1 s) with children `plan` (self 2.5 s),
  `gemm` (self 6 s) and `permute` (self 0.5 s).

- [ ] **Step 1: Write the failing tests** `dev/profiling/test_report.py` (plain `assert`, runnable as a script)

```python
rows = report.load_profile(FIXTURE / "profile.csv")
def shares_sum_to_100():                         # Review Focus 1
    assert abs(sum(s for _, s in report.self_shares(rows)) - 1.0) < 1e-9
def shares_ranked():
    assert [n for n, _ in report.self_shares(rows)] == ["gemm", "plan", "run", "permute"]
def hotspots_cover_80_percent():
    assert report.hotspots(rows, 0.80) == ["gemm", "plan"]   # 60 % + 25 % = 85 %
def writes_outputs(tmp):                         # runs main on a copy of the fixture dir
    assert (tmp / "report" / "time_breakdown.png").exists()
    assert "gemm" in (tmp / "report" / "report.md").read_text()
def empty_csv(tmp):                              # Review Focus 5: header only → exit 1, one-line message
    ...
```

Register in CTest (dev only): `add_test(NAME test_report COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/../profiling/test_report.py)`
with `find_package(Python3 COMPONENTS Interpreter)` and `ENVIRONMENT MPLCONFIGDIR=${CMAKE_BINARY_DIR}/mplconfig`.

- [ ] **Step 2: Run to verify it fails**

Run: `ctest --preset tn-dev -R test_report`
Expected: FAIL — `report.py` not found / import error.

- [ ] **Step 3: Implement `report.py`** (matplotlib `Agg` backend; stdlib `csv`; no pandas).

- [ ] **Step 4: Verify**

Run: `ctest --preset tn-dev`
Expected: 5/5 passed.

Run: `MPLCONFIGDIR=$TMPDIR/mpl python3 project_tensor_network/dev/profiling/report.py $TMPDIR/tn-prof`
Expected: writes `report/time_breakdown.png` and `report/report.md` for the real `tn_sim` run from Task 3; open the PNG and check labels are readable.

- [ ] **Step 5: Commit**

```bash
git add project_tensor_network
git commit -m "Add generated profiling report with time breakdown and hotspots"
```
