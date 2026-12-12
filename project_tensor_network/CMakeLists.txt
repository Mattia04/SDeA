# Tensor network contraction engine. Design: docs/design.md
#
# TN_BUILD_MODE selects one of three builds of the same core:
#   dev     correctness: TN_CHECKS (TN_ASSERT), sanitizers, tests
#   profile speed analysis: sim flags + TN_PROFILE (timers)
#   sim     real runs: full optimisation, no checks, no timers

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

add_library(tn_core STATIC
		core/src/build_info.cpp)
target_include_directories(tn_core PUBLIC core/include)
target_link_libraries(tn_core PUBLIC common)
if(NOT TN_BUILD_MODE STREQUAL "sim")
	# Timers: used by the profile build, and by the dev tests that check them.
	target_sources(tn_core PRIVATE core/src/profile.cpp)
endif()

if(TN_BUILD_MODE STREQUAL "dev")
	set(_tn_sanitize -fsanitize=address,undefined)
	target_compile_definitions(tn_core PUBLIC TN_CHECKS)
	# assert() must stay live in dev even with a Release build type (it adds -DNDEBUG).
	target_compile_options(tn_core PUBLIC -UNDEBUG)
	target_compile_options(tn_core PUBLIC -O1 -g -fno-omit-frame-pointer ${_tn_sanitize})
	target_link_options(tn_core PUBLIC ${_tn_sanitize})
else()
	if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
		set(_tn_arch -mcpu=native)
	elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64)$")
		set(_tn_arch -march=native)
	endif()
	target_compile_definitions(tn_core PUBLIC NDEBUG)
	target_compile_options(tn_core PUBLIC -O3 -g ${_tn_arch})
	if(TN_BUILD_MODE STREQUAL "profile")
		target_compile_definitions(tn_core PUBLIC TN_PROFILE)
	endif()
endif()

add_executable(tn_sim sim/main.cpp)
target_link_libraries(tn_sim PRIVATE tn_core)

if(TN_BUILD_MODE STREQUAL "dev")
	add_subdirectory(dev/tests)
endif()
