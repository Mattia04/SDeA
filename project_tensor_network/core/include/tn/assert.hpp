//
// assert.hpp: TN_ASSERT, a correctness check that exists only in the dev build.
//
// In the dev build (TN_CHECKS defined) the condition is evaluated exactly once; if it is false
// the program prints "TN_ASSERT failed: <cond> - <msg> at <file>:<line>" to stderr and aborts.
// In the profile and sim builds the condition is never evaluated, costs nothing and leaves no
// strings in the binary.
//
// Conditions must have no side effects, so removing them cannot change results.
//
#pragma once

#if defined(TN_CHECKS)

#include <cstdio>
#include <cstdlib>

namespace tn::detail
{
	/**
	 * @brief Reports a failed TN_ASSERT and aborts the program.
	 */
	[[noreturn]] inline void assert_failed(const char* condition, const char* message, const char* file,
	                                       int line) noexcept
	{
		std::fprintf(stderr, "TN_ASSERT failed: %s - %s at %s:%d\n", condition, message, file, line);
		std::abort();
	}
} // namespace tn::detail

#define TN_ASSERT(condition, message)                                                                        \
	((condition) ? static_cast<void>(0)                                                                      \
	             : ::tn::detail::assert_failed(#condition, message, __FILE__, __LINE__))

#else

#define TN_ASSERT(condition, message) static_cast<void>(sizeof(condition))

#endif
