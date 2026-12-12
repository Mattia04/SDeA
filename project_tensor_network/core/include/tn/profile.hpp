//
// profile.hpp: timers for the profile build (docs/design.md §5).
//
// TN_PROFILE_SCOPE("name") times the rest of the enclosing block with common::StopWatch.
// In the profile build (TN_PROFILE defined) results go to tn::profile::Registry; in the dev and
// sim builds the macro expands to nothing.
//
// Self time: when a scope ends, its duration is added to the child time of the scope that
// encloses it, so self time = total time - time spent in directly nested scopes. Reports use self
// time, so shares never count nested work twice. A scope nested inside itself (recursion) is
// timed only by its outermost occurrence.
//
// Each scope costs about 1 microsecond: wrap whole operations, never inner loops.
// Not thread-safe (the engine is single-threaded until milestone 8).
//
#pragma once

#include <cstddef>
#include <functional>
#include <map>
#include <ostream>
#include <string>
#include <string_view>
#include <vector>

#include "common/timing.hpp"

namespace tn::profile
{
	/**
	 * @brief Statistics of one named scope.
	 */
	struct Entry
	{
		/** @brief Scope name, as written in TN_PROFILE_SCOPE. */
		std::string name;

		/** @brief Accumulated time and count of the outermost runs of this scope. */
		common::StopWatch watch;

		/** @brief Number of runs of this scope that are active right now (> 1 only in recursion). */
		int depth = 0;

		/** @brief Time spent in scopes nested directly inside this one, in seconds. */
		double child_seconds = 0.0;

		/** @brief Every scope this one has run directly inside. */
		std::vector<const Entry*> parents;

		/** @brief True if this scope has run with no enclosing scope. */
		bool top_level = false;
	};

	/**
	 * @brief Process-wide collection of scope statistics.
	 */
	class Registry
	{
	public:
		/**
		 * @brief The single registry of the process.
		 */
		static Registry& instance();

		/**
		 * @brief The entry for `name`, created on first use.
		 *
		 * The returned reference stays valid for the whole program, also across reset().
		 */
		Entry& entry(std::string_view name);

		/**
		 * @brief Number of completed outermost runs of `name`; 0 if the name is unknown.
		 */
		[[nodiscard]] std::size_t count(std::string_view name) const;

		/**
		 * @brief Total time of `name` in seconds; 0 if the name is unknown.
		 */
		[[nodiscard]] double total_seconds(std::string_view name) const;

		/**
		 * @brief Total time of `name` minus the time in directly nested scopes; 0 if unknown.
		 */
		[[nodiscard]] double self_seconds(std::string_view name) const;

		/**
		 * @brief Sets every statistic to zero, keeping the entries.
		 */
		void reset();

		/**
		 * @brief Writes all statistics as CSV.
		 *
		 * One header line `scope,parents,count,total_s,self_s,mean_s,stddev_s`, then one row per
		 * scope sorted by name. `parents` lists the enclosing scopes, sorted and separated by `|`;
		 * `(top)` means "no enclosing scope".
		 */
		void write_csv(std::ostream& out) const;

		/**
		 * @brief Marks `entry` as the innermost active scope. Called by ScopedTimer.
		 */
		void push(Entry& entry);

		/**
		 * @brief Ends the innermost active scope, which lasted `seconds`. Called by ScopedTimer.
		 */
		void pop(double seconds);

	private:
		Registry() = default;

		[[nodiscard]] const Entry* find(std::string_view name) const;

		std::map<std::string, Entry, std::less<>> entries_;
		std::vector<Entry*> active_;
	};

	/**
	 * @brief Times its own lifetime into an Entry. Use it through TN_PROFILE_SCOPE.
	 */
	class ScopedTimer
	{
	public:
		explicit ScopedTimer(Entry& entry) noexcept;
		~ScopedTimer();

		ScopedTimer(const ScopedTimer&) = delete;
		ScopedTimer& operator=(const ScopedTimer&) = delete;
		ScopedTimer(ScopedTimer&&) = delete;
		ScopedTimer& operator=(ScopedTimer&&) = delete;

	private:
		Entry& entry_;
	};
} // namespace tn::profile

#define TN_PROFILE_CONCAT_INNER(a, b) a##b
#define TN_PROFILE_CONCAT(a, b) TN_PROFILE_CONCAT_INNER(a, b)

#if defined(TN_PROFILE)
// `"" name ""` only compiles for a string literal. That is required: each use caches its entry
// on first run, so a name computed at run time would record every call under the first name.
#define TN_PROFILE_SCOPE(name)                                                                               \
	static ::tn::profile::Entry& TN_PROFILE_CONCAT(tn_profile_entry_, __LINE__) =                            \
	        ::tn::profile::Registry::instance().entry("" name "");                                           \
	const ::tn::profile::ScopedTimer TN_PROFILE_CONCAT(tn_profile_timer_, __LINE__)(                         \
	        TN_PROFILE_CONCAT(tn_profile_entry_, __LINE__))
#else
#define TN_PROFILE_SCOPE(name) static_cast<void>(0)
#endif
