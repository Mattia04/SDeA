//
// test_build_info.cpp: smoke test; the test suite only exists in the dev build.
//
#include <cassert>

#include "tn/build_info.hpp"

// assert() must be live in the dev build even when configured with a Release build type,
// otherwise every test would pass without checking anything.
#ifdef NDEBUG
#error "NDEBUG is defined in the dev build: test asserts would be disabled"
#endif

int main()
{
	static_assert(tn::build_mode == tn::BuildMode::dev, "tests are only built in dev");
	static_assert(tn::checks_enabled && !tn::profiling_enabled);
	assert(tn::build_mode_name() == "dev");
}
