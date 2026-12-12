//
// TN_ASSERT(cond, msg): a correctness check that exists only in the dev build.
//
// - dev (TN_CHECKS defined): `cond` is evaluated exactly once; if it is false, the program prints
//   "TN_ASSERT failed: <cond> - <msg> at <file>:<line>" to stderr and aborts.
// - profile and sim: the macro expands to `((void)sizeof(cond))`. The condition is never
//   evaluated, costs nothing at run time, and leaves no strings in the binary.
//
// Rule: conditions must have no side effects, so removing them cannot change results.
//
#pragma once

#if defined(TN_CHECKS)

#include <cstdio>
#include <cstdlib>

namespace tn::detail
{
	[[noreturn]] inline void assert_failed(const char* cond, const char* msg, const char* file, int line) noexcept
	{
		std::fprintf(stderr, "TN_ASSERT failed: %s - %s at %s:%d\n", cond, msg, file, line);
		std::abort();
	}
}

#define TN_ASSERT(cond, msg) \
	((cond) ? static_cast<void>(0) : ::tn::detail::assert_failed(#cond, msg, __FILE__, __LINE__))

#else

#define TN_ASSERT(cond, msg) static_cast<void>(sizeof(cond))

#endif
