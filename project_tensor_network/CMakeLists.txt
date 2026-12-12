# Tensor network contraction engine. Design: docs/design.md, style: docs/style.md.
#
# TN_BUILD_MODE selects one of three builds of the same core:
#   dev      correctness: TN_CHECKS (TN_ASSERT), sanitizers, tests
#   profile  speed analysis: sim flags + TN_PROFILE (timers)
#   sim      real runs: full optimisation, no checks, no timers

set(TN_SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR})

# ---------------------------------------------------------------- build mode

# Without a preset: Debug gives the dev build, anything else the sim build.
if(CMAKE_BUILD_TYPE STREQUAL "Debug")
	set(_tn_default_mode dev)
else()
	set(_tn_default_mode sim)
endif()

set(TN_BUILD_MODE ${_tn_default_mode} CACHE STRING "Tensor network build: dev, profile or sim")
set_property(CACHE TN_BUILD_MODE PROPERTY STRINGS dev profile sim)
if(NOT TN_BUILD_MODE MATCHES "^(dev|profile|sim)$")
	message(FATAL_ERROR "TN_BUILD_MODE must be dev, profile or sim (got '${TN_BUILD_MODE}')")
endif()
message(STATUS "Tensor network build mode: ${TN_BUILD_MODE}")

# ---------------------------------------------------------------- core library

add_library(tn_core STATIC
	core/src/build_info.cpp
)
target_include_directories(tn_core PUBLIC core/include)
target_link_libraries(tn_core PUBLIC common)

# Timers: used by the profile build, and by the dev tests that check them.
if(NOT TN_BUILD_MODE STREQUAL "sim")
	target_sources(tn_core PRIVATE core/src/profile.cpp)
endif()

# ---------------------------------------------------------------- flags per build

if(TN_BUILD_MODE STREQUAL "dev")
	set(_tn_sanitizers -fsanitize=address,undefined)
	target_compile_definitions(tn_core PUBLIC TN_CHECKS)
	# -UNDEBUG keeps assert() live even with a Release build type (which adds -DNDEBUG).
	target_compile_options(tn_core PUBLIC -O1 -g -fno-omit-frame-pointer -UNDEBUG ${_tn_sanitizers})
	# On top of the repository's -Wall -Wextra -Wpedantic (root CMakeLists.txt). Warnings only,
	# never errors.
	target_compile_options(tn_core PUBLIC
		-Wconversion -Wsign-conversion # silent narrowing, signed/unsigned mixing (index bugs)
		-Wshadow                       # a local hiding a member or an outer variable
		-Wold-style-cast               # C casts: use static_cast and friends
		-Wnon-virtual-dtor             # polymorphic class without a virtual destructor
		-Woverloaded-virtual           # an overload hiding a base class virtual
		-Wnull-dereference             # paths the optimiser proves dereference null
		-Wdouble-promotion             # float silently promoted to double (metal backend)
	)
	target_link_options(tn_core PUBLIC ${_tn_sanitizers})
else()
	if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
		set(_tn_arch_flag -mcpu=native)
	elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64)$")
		set(_tn_arch_flag -march=native)
	endif()
	target_compile_definitions(tn_core PUBLIC NDEBUG)
	target_compile_options(tn_core PUBLIC -O3 -g ${_tn_arch_flag})
	if(TN_BUILD_MODE STREQUAL "profile")
		target_compile_definitions(tn_core PUBLIC TN_PROFILE)
	endif()
endif()

# ---------------------------------------------------------------- executables and tests

# tn_sim: the simulation executable.
add_executable(tn_sim sim/main.cpp)
target_link_libraries(tn_sim PRIVATE tn_core)

# Tests exist only in the dev build.
if(TN_BUILD_MODE STREQUAL "dev")
	add_subdirectory(dev/tests)
endif()
