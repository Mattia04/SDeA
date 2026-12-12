// TN_ASSERT on a false condition must stop the program (CTest WILL_FAIL).
#include "tn/assert.hpp"

int main()
{
	TN_ASSERT(false, "expected failure");
	return 0;
}
