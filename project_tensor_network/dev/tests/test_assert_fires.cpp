//
// test_assert_fires.cpp: a false TN_ASSERT stops the program (checked by expect_abort.cmake).
//
#include "tn/assert.hpp"

int main()
{
	TN_ASSERT(false, "expected failure");
	return 0;
}
