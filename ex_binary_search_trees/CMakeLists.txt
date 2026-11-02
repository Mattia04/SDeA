add_executable(ex_binary_search_trees main.cpp
        binary_search_tree.h)
target_link_libraries(ex_binary_search_trees PRIVATE common)

add_executable(binary_search_tree_test binary_search_tree_test.cpp
        binary_search_tree.h)
add_test(NAME binary_search_tree_test COMMAND binary_search_tree_test)
