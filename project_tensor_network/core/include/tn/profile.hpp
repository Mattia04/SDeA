//
// Timers for the profile build (see docs/design.md §5).
//
// TN_PROFILE_SCOPE("name") times the rest of the enclosing block with common::StopWatch.
// - profile build (TN_PROFILE defined): active; results go to tn::profile::Registry.
// - dev and sim builds: expands to nothing.
//
// Nesting: each name remembers the scope that was active the first time it ran (its parent).
// When a scope ends, its duration is added to the active parent's child time, so
// self time = total time - time spent in directly nested scopes. Reports use self time,
// so shares never double-count. A name nested inside itself (recursion) is timed only by
// its outermost scope.
//
// Wrap whole operations only: each scope costs about 1 microsecond.
// Not thread-safe (single-threaded engine until milestone 8).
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
	/// Statistics of one named scope.
	struct Entry
	{
		std::string name;
		common::StopWatch watch;
		int depth = 0;                  ///< Active (nested) scopes of this name right now.
		double child_seconds = 0.0;     ///< Time spent in directly nested scopes.
		const Entry* parent = nullptr;  ///< Scope active when this name first ran; nullptr = top level.
	};

	/// Process-wide collection of scope statistics.
	class Registry
	{
	public:
		static Registry& instance();

		/// The entry for `name`, created on first use. The reference stays valid forever.
		Entry& entry(std::string_view name);

		/// Completed (outermost) runs of `name`; 0 if unknown.
		[[nodiscard]] std::size_t count(std::string_view name) const;
		/// Total time of `name` in seconds; 0 if unknown.
		[[nodiscard]] double total_seconds(std::string_view name) const;
		/// Total time minus time in directly nested scopes; 0 if unknown.
		[[nodiscard]] double self_seconds(std::string_view name) const;

		/// Zeroes every statistic. Entries are kept so cached references stay valid.
		void reset();

		/// One header line, then one row per scope sorted by name:
		/// scope,parent,count,total_s,self_s,mean_s,stddev_s (parent empty at top level).
		void write_csv(std::ostream& out) const;

		/// Used by ScopedTimer.
		void push(Entry& e);
		void pop(double seconds);

	private:
		Registry() = default;
		[[nodiscard]] const Entry* find(std::string_view name) const;

		std::map<std::string, Entry, std::less<>> entries_;
		std::vector<Entry*> active_;
	};

	/// Times its lifetime into an Entry. Use through TN_PROFILE_SCOPE.
	class ScopedTimer
	{
	public:
		explicit ScopedTimer(Entry& e) noexcept;
		~ScopedTimer();
		ScopedTimer(const ScopedTimer&) = delete;
		ScopedTimer& operator=(const ScopedTimer&) = delete;
		ScopedTimer(ScopedTimer&&) = delete;
		ScopedTimer& operator=(ScopedTimer&&) = delete;

	private:
		Entry& entry_;
	};
}

#define TN_PROFILE_CONCAT_INNER(a, b) a##b
#define TN_PROFILE_CONCAT(a, b) TN_PROFILE_CONCAT_INNER(a, b)

#if defined(TN_PROFILE)
#define TN_PROFILE_SCOPE(name) \
	static ::tn::profile::Entry& TN_PROFILE_CONCAT(tn_prof_entry_, __LINE__) = \
		::tn::profile::Registry::instance().entry(name); \
	const ::tn::profile::ScopedTimer TN_PROFILE_CONCAT(tn_prof_timer_, __LINE__){TN_PROFILE_CONCAT(tn_prof_entry_, __LINE__)}
#else
#define TN_PROFILE_SCOPE(name) static_cast<void>(0)
#endif
