// TN_ASSERT on a false condition must stop the program (checked by expect_abort.cmake).
#include "tn/assert.hpp"

int main()
{
	TN_ASSERT(false, "expected failure");
	return 0;
}
