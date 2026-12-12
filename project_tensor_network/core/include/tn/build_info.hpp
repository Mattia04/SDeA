//
// build_info.hpp: which of the three builds this code was compiled in (docs/design.md §4).
//
#pragma once

#include <string_view>

#if defined(TN_CHECKS) && defined(TN_PROFILE)
#error "TN_CHECKS and TN_PROFILE are exclusive: dev timings are not comparable to sim timings"
#endif

namespace tn
{
	/**
	 * @brief The three builds of the same core.
	 *
	 * - `dev`: TN_CHECKS defined (TN_ASSERT active, sanitizers), tests built.
	 * - `profile`: optimised exactly like sim, TN_PROFILE defined (timers active).
	 * - `sim`: optimised, no checks, no timers.
	 */
	enum class BuildMode
	{
		dev,
		profile,
		sim
	};

	/**
	 * @brief The build this translation unit was compiled in.
	 */
#if defined(TN_CHECKS)
	inline constexpr BuildMode build_mode = BuildMode::dev;
#elif defined(TN_PROFILE)
	inline constexpr BuildMode build_mode = BuildMode::profile;
#else
	inline constexpr BuildMode build_mode = BuildMode::sim;
#endif

	/**
	 * @brief True when TN_ASSERT and invariant checks are compiled in.
	 */
	inline constexpr bool checks_enabled = build_mode == BuildMode::dev;

	/**
	 * @brief True when TN_PROFILE_SCOPE timers are compiled in.
	 */
	inline constexpr bool profiling_enabled = build_mode == BuildMode::profile;

	/**
	 * @brief Name of the build: "dev", "profile" or "sim".
	 */
	[[nodiscard]] std::string_view build_mode_name() noexcept;
} // namespace tn
