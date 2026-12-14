# Tests of the tensor network project. Only built in the dev build (docs/design.md §4).
#
# Every test name starts with "test_": the tn-dev test preset runs only those, so other
# exercises in this repository cannot break or slow down this test suite.

# tn_add_executable(name): builds <name>.cpp and links tn_core. The program is built by tn_dev
# and before tn_tests runs the tests (both targets are in ../../CMakeLists.txt).
function(tn_add_executable name)
	add_executable(${name} ${name}.cpp)
	target_link_libraries(${name} PRIVATE tn_core)
	add_dependencies(tn_dev ${name})
	add_dependencies(tn_tests ${name})
endfunction()

# tn_add_test(name): a test executable that passes when it exits with 0.
function(tn_add_test name)
	tn_add_executable(${name})
	add_test(NAME ${name} COMMAND ${name})
endfunction()

# ---------------------------------------------------------------- C++ tests

tn_add_test(test_build_info)
tn_add_test(test_assert)

# The dev build has timers off; this test turns them on for itself.
tn_add_test(test_profile)
target_compile_definitions(test_profile PRIVATE TN_PROFILE)

# A false TN_ASSERT must abort with file, line and message. CTest's WILL_FAIL does not accept an
# abort as an expected failure, so expect_abort.cmake runs the program and checks both.
tn_add_executable(test_assert_fires)
add_test(NAME test_assert_fires
	COMMAND ${CMAKE_COMMAND}
		-DPROGRAM=$<TARGET_FILE:test_assert_fires>
		"-DEXPECT=TN_ASSERT failed: false - expected failure at"
		-P ${CMAKE_CURRENT_SOURCE_DIR}/expect_abort.cmake
)

# An out-of-range std::span index must stop the dev build (standard library hardening), even
# where the address sanitizer cannot see it. The message differs between libc++ and libstdc++;
# both contain "size()".
tn_add_executable(test_hardening_fires)
add_test(NAME test_hardening_fires
	COMMAND ${CMAKE_COMMAND}
		-DPROGRAM=$<TARGET_FILE:test_hardening_fires>
		"-DEXPECT=size()"
		-P ${CMAKE_CURRENT_SOURCE_DIR}/expect_abort.cmake
)

# TN_PROFILE_SCOPE must reject names that are not string literals, at compile time.
add_test(NAME test_profile_rejects_dynamic_name
	COMMAND ${CMAKE_CXX_COMPILER} -std=c++23 -fsyntax-only -DTN_PROFILE
		-I${TN_SOURCE_DIR}/core/include -I${PROJECT_SOURCE_DIR}
		${CMAKE_CURRENT_SOURCE_DIR}/compile_fail_dynamic_scope_name.cpp
)
set_tests_properties(test_profile_rejects_dynamic_name PROPERTIES WILL_FAIL TRUE)

# ---------------------------------------------------------------- Python tests

# The profiling report generator runs in the project's uv environment (pyproject.toml).
find_program(TN_UV NAMES uv)
if(TN_UV)
	add_test(NAME test_report
		COMMAND ${TN_UV} run --project ${TN_SOURCE_DIR}
			python ${TN_SOURCE_DIR}/dev/profiling/test_report.py
	)
	set_tests_properties(test_report PROPERTIES
		ENVIRONMENT "MPLCONFIGDIR=${CMAKE_BINARY_DIR}/mplconfig;MPLBACKEND=Agg"
	)
else()
	message(WARNING "uv not found: test_report is skipped (install uv, then run `uv sync` in ${TN_SOURCE_DIR})")
endif()
