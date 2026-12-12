# Tests exist only in the dev build (see docs/design.md §4).

# tn_tests builds every test (the tn-dev build preset targets it, so unrelated
# exercises in this repository cannot break the tensor network build).
add_custom_target(tn_tests)

# tn_add_test(name): builds <name>.cpp, links tn_core and registers it with CTest.
# Test names start with "test_": the tn-dev test preset runs only those.
function(tn_add_test name)
	add_executable(${name} ${name}.cpp)
	add_dependencies(tn_tests ${name})
	target_link_libraries(${name} PRIVATE tn_core)
	add_test(NAME ${name} COMMAND ${name})
endfunction()

tn_add_test(test_build_info)
tn_add_test(test_assert)

# test_assert_fires must abort with file, line and message.
add_executable(test_assert_fires test_assert_fires.cpp)
add_dependencies(tn_tests test_assert_fires)
target_link_libraries(test_assert_fires PRIVATE tn_core)
add_test(NAME test_assert_fires
		COMMAND ${CMAKE_COMMAND}
		-DPROGRAM=$<TARGET_FILE:test_assert_fires>
		"-DEXPECT=TN_ASSERT failed: false - expected failure at"
		-P ${CMAKE_CURRENT_SOURCE_DIR}/expect_abort.cmake)

# The dev build has timers off; this test turns them on for itself.
tn_add_test(test_profile)
target_compile_definitions(test_profile PRIVATE TN_PROFILE)

# Profiling report generator (Python), run inside the project's uv environment
# (project_tensor_network/pyproject.toml; `uv sync` creates it).
find_program(TN_UV NAMES uv)
if(TN_UV)
	add_test(NAME test_report
			COMMAND ${TN_UV} run --project ${PROJECT_SOURCE_DIR}/project_tensor_network
			python ${CMAKE_CURRENT_SOURCE_DIR}/../profiling/test_report.py)
	set_tests_properties(test_report PROPERTIES
			ENVIRONMENT "MPLCONFIGDIR=${CMAKE_BINARY_DIR}/mplconfig;MPLBACKEND=Agg")
else()
	message(WARNING "uv not found: test_report is skipped (install uv, then `uv sync` in project_tensor_network)")
endif()

# TN_PROFILE_SCOPE must reject non-literal names at compile time.
add_test(NAME test_profile_rejects_dynamic_name
		COMMAND ${CMAKE_CXX_COMPILER} -std=c++23 -fsyntax-only -DTN_PROFILE
		-I${PROJECT_SOURCE_DIR}/project_tensor_network/core/include -I${PROJECT_SOURCE_DIR}
		${CMAKE_CURRENT_SOURCE_DIR}/compile_fail_dynamic_scope_name.cpp)
set_tests_properties(test_profile_rejects_dynamic_name PROPERTIES WILL_FAIL TRUE)
