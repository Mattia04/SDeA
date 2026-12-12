// Smoke test: the test suite only exists in the dev build.
#include <cassert>
#include "tn/build_info.hpp"

int main()
{
	static_assert(tn::build_mode == tn::BuildMode::dev, "tests are only built in dev");
	static_assert(tn::checks_enabled && !tn::profiling_enabled);
	assert(tn::build_mode_name() == "dev");
}
