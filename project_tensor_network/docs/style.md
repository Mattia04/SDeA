# Coding style

One convention per language, enforced by tools so nobody has to remember the details.
Rule zero: **consistency with the code around you beats personal preference.**

```sh
cd project_tensor_network
uv run clang-format -i $(git ls-files '*.cpp' '*.hpp')   # C++ layout
uv run ruff format . && uv run ruff check .              # Python layout + lint
```

## C++

The C++ style is the one already used in this repository (`common/timing.hpp`,
`ex_binary_search_trees/`), written down and enforced by `.clang-format`.

**Layout** (clang-format does this)
- Tabs for indentation (width 4), 110 columns.
- Braces on their own line for namespaces, classes, functions and control statements.
- Namespace contents are indented; each closing brace says which namespace it closes
  (`} // namespace tn::profile`).
- `T& x`, `T* p`: the symbol sticks to the type.
- Includes in three blocks: standard library, `common/`, `tn/`; each sorted.

**Naming**

| What | Style | Example |
|---|---|---|
| Types (classes, structs, enums) | `PascalCase` | `ScopedTimer`, `BuildMode` |
| Functions, variables, parameters | `snake_case` | `write_csv`, `child_seconds` |
| Private data members | `snake_case_` | `entries_`, `active_` |
| Public struct fields | `snake_case` | `Entry::depth` |
| Constants (`constexpr`) and enum values | `snake_case` | `checks_enabled`, `BuildMode::dev` |
| Macros | `TN_UPPER_CASE` | `TN_ASSERT` |
| Namespaces | short `snake_case` | `tn`, `tn::profile`, `tn::detail` |
| Files | `snake_case.hpp` / `.cpp` | `build_info.hpp` |

**Comments**
- Each file starts with a short `//` block saying what the file is for.
- Every public declaration in a header has a Doxygen comment: `/** @brief ... */`, plus
  `@param` / `@return` when they are not obvious.
- Inside function bodies, `//` comments explain *why*, not *what*.
- No trailing `///<` comments: put the documentation above the member.

**Other rules**
- `#pragma once` in headers.
- `[[nodiscard]]` on functions whose result must not be ignored; `noexcept` when a function
  cannot throw.
- Prefer `static_cast<void>(0)` to `(void)0` in macros.
- `TN_ASSERT` conditions must have no side effects.

## CMake

- Lower-case commands, tabs for indentation.
- Project variables are `TN_UPPER_CASE`; internal helper variables start with `_tn_`.
- A comment above each target or option says what it is for.

## Python

PEP 8, enforced by Ruff (configured in `pyproject.toml`).

- 4 spaces, 99 columns (the longest limit PEP 8 allows), double quotes.
- `snake_case` for functions and variables, `PascalCase` for classes, `UPPER_CASE` for module
  constants. No one-letter names except loop counters and coordinates (`i`, `x`, `y`).
- Imports at the top, sorted: standard library, third-party, project.
- One statement per line: no `;`, no `if x: y` on one line.
- Every module, public function and class has a Google-style docstring
  (`Args:`, `Returns:`, `Raises:` sections when they add information).
- Type hints on public function signatures.
