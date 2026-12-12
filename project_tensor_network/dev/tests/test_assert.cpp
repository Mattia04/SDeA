//
// test_assert.cpp: TN_ASSERT in the dev build evaluates its condition exactly once.
//
#include <cassert>

#include "tn/assert.hpp"

int main()
{
	int n = 0;
	TN_ASSERT((++n, true), "side effect counter");
	assert(n == 1);
	TN_ASSERT(1 + 1 == 2, "arithmetic");
}
