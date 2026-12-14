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
	# Bounds checks inside the standard library (vector[i], span[i], ...), which the sanitizers
	# miss when an index stays inside the allocation. One define per library; each ignores the
	# other's: libc++ (Apple clang, LLVM) and libstdc++ (GCC).
	target_compile_definitions(tn_core PUBLIC
		_LIBCPP_HARDENING_MODE=_LIBCPP_HARDENING_MODE_DEBUG
		_GLIBCXX_ASSERTIONS
	)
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
	# Frame pointers: sampling profilers (Instruments, perf) can then walk the call stack. Set in
	# both builds so the profile build stays exactly the sim build plus timers.
	target_compile_options(tn_core PUBLIC -O3 -g -fno-omit-frame-pointer ${_tn_arch_flag})
	if(TN_BUILD_MODE STREQUAL "profile")
		target_compile_definitions(tn_core PUBLIC TN_PROFILE)
	endif()
endif()

# ---------------------------------------------------------------- executables and tests

# The program (sim/main.cpp). Its executable is named after the build it belongs to: tn_dev,
# tn_profile or tn_sim, so a binary always says which build it is. The target's own name,
# tn_program, mentions no build. It goes to <build>/bin/: in the dev build a file
# project_tensor_network/tn_dev would clash with the tn_dev target below (Ninja rejects that).
add_executable(tn_program sim/main.cpp)
set_target_properties(tn_program PROPERTIES
	OUTPUT_NAME tn_${TN_BUILD_MODE}
	RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin
)
target_link_libraries(tn_program PRIVATE tn_core)

# ---------------------------------------------------------------- targets for CLion and the command line

# Five targets, defined in the dev build only (CLion loads the dev build):
#   tn_dev       builds the dev build: core, the tn_dev executable and the test programs
#   tn_tests     builds the test programs and runs every test
#   tn_profile   configures and builds the profile build: the tn_profile executable
#   tn_sim       configures and builds the sim build: the tn_sim executable
#   tn_buildall  all of the above, then the C++ and Python style checks
# The profile and sim builds are separate CMake builds, driven through their presets, which live
# in the repository root. CLion's run configurations, which build these targets and then run the
# matching executable, are in the repository's .run/ folder.
if(TN_BUILD_MODE STREQUAL "dev")
	add_custom_target(tn_dev)
	add_dependencies(tn_dev tn_program)

	add_custom_target(tn_tests
		COMMAND ${CMAKE_CTEST_COMMAND} --test-dir ${CMAKE_BINARY_DIR} --output-on-failure -R "^test_"
		COMMENT "Running the tests"
		USES_TERMINAL
		VERBATIM
	)

	foreach(_tn_mode profile sim)
		add_custom_target(tn_${_tn_mode}
			COMMAND ${CMAKE_COMMAND} --preset tn-${_tn_mode}
			COMMAND ${CMAKE_COMMAND} --build --preset tn-${_tn_mode}
			WORKING_DIRECTORY ${CMAKE_SOURCE_DIR}
			COMMENT "Building the ${_tn_mode} build"
			USES_TERMINAL
			VERBATIM
		)
	endforeach()

	# Tests exist only in the dev build; each test program is added to tn_dev and tn_tests.
	add_subdirectory(dev/tests)

	# tn_buildall: compiles all three builds (so code only one build compiles, such as the
	# #if TN_PROFILE blocks, is compiled every time), runs the tests and checks the style.
	set(_tn_style_checks)
	if(TN_UV)
		file(GLOB_RECURSE _tn_cpp_files CONFIGURE_DEPENDS
			${TN_SOURCE_DIR}/core/*.hpp ${TN_SOURCE_DIR}/core/*.cpp
			${TN_SOURCE_DIR}/sim/*.cpp ${TN_SOURCE_DIR}/dev/tests/*.cpp
		)
		set(_tn_uv_run ${TN_UV} run --project ${TN_SOURCE_DIR})
		set(_tn_style_checks
			COMMAND ${_tn_uv_run} ruff check ${TN_SOURCE_DIR}
			COMMAND ${_tn_uv_run} ruff format --check ${TN_SOURCE_DIR}
			COMMAND ${_tn_uv_run} clang-format --dry-run --Werror ${_tn_cpp_files}
		)
	else()
		message(WARNING "uv not found: tn_buildall skips the style checks")
	endif()
	add_custom_target(tn_buildall
		${_tn_style_checks}
		COMMENT "Checking the code style"
		USES_TERMINAL
		VERBATIM
	)
	add_dependencies(tn_buildall tn_dev tn_tests tn_profile tn_sim)
endif()
