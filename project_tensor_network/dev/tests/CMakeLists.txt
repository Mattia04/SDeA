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
