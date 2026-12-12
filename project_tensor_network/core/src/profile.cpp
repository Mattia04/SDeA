//
// profile.cpp: the timer registry behind TN_PROFILE_SCOPE (compiled in the dev and profile builds).
//
#include "tn/profile.hpp"

#include <algorithm>
#include <iomanip>

#include "tn/assert.hpp"

namespace tn::profile
{
	Registry& Registry::instance()
	{
		static Registry registry;
		return registry;
	}

	Entry& Registry::entry(std::string_view name)
	{
		TN_ASSERT(name.find_first_of(",\n") == std::string_view::npos,
		          "scope names cannot contain ',' or newlines (CSV)");

		auto it = entries_.find(name);
		if (it == entries_.end())
		{
			it = entries_.emplace(std::string(name), Entry{}).first;
			it->second.name = it->first;
		}
		return it->second;
	}

	const Entry* Registry::find(std::string_view name) const
	{
		const auto it = entries_.find(name);
		return it == entries_.end() ? nullptr : &it->second;
	}

	std::size_t Registry::count(std::string_view name) const
	{
		const Entry* entry = find(name);
		return entry ? entry->watch.count() : 0;
	}

	double Registry::total_seconds(std::string_view name) const
	{
		const Entry* entry = find(name);
		return entry ? entry->watch.elapsed() : 0.0;
	}

	double Registry::self_seconds(std::string_view name) const
	{
		const Entry* entry = find(name);
		return entry ? entry->watch.elapsed() - entry->child_seconds : 0.0;
	}

	void Registry::reset()
	{
		for (auto& [name, entry] : entries_)
		{
			entry.watch.reset();
			entry.child_seconds = 0.0;
		}
	}

	void Registry::push(Entry& entry)
	{
		if (active_.empty())
		{
			entry.top_level = true;
		}
		else if (std::ranges::find(entry.parents, active_.back()) == entry.parents.end())
		{
			entry.parents.push_back(active_.back());
		}
		active_.push_back(&entry);
	}

	void Registry::pop(double seconds)
	{
		TN_ASSERT(!active_.empty(), "profile scope stack underflow");

		active_.pop_back();
		if (!active_.empty())
		{
			active_.back()->child_seconds += seconds;
		}
	}

	void Registry::write_csv(std::ostream& out) const
	{
		const auto old_flags = out.flags();
		const auto old_precision = out.precision();
		out << std::setprecision(9);

		out << "scope,parents,count,total_s,self_s,mean_s,stddev_s\n";
		for (const auto& [name, entry] : entries_)
		{
			std::vector<std::string_view> parents;
			if (entry.top_level)
			{
				parents.emplace_back("(top)");
			}
			for (const Entry* parent : entry.parents)
			{
				parents.emplace_back(parent->name);
			}
			std::ranges::sort(parents);

			out << name << ',';
			for (std::size_t i = 0; i < parents.size(); ++i)
			{
				out << (i > 0 ? "|" : "") << parents[i];
			}
			out << ',' << entry.watch.count() << ',' << entry.watch.elapsed() << ','
			    << entry.watch.elapsed() - entry.child_seconds << ',' << entry.watch.get_average() << ','
			    << entry.watch.get_stddev() << '\n';
		}

		out.flags(old_flags);
		out.precision(old_precision);
	}

	ScopedTimer::ScopedTimer(Entry& entry) noexcept : entry_(entry)
	{
		// Only the outermost run of a scope times it (recursion would end the interval early).
		if (entry_.depth++ == 0)
		{
			Registry::instance().push(entry_);
			entry_.watch.start();
		}
	}

	ScopedTimer::~ScopedTimer()
	{
		if (--entry_.depth == 0)
		{
			// Measure the interval exactly as the stopwatch records it, so that
			// parent self time = parent total - sum of the children's totals.
			const double before = entry_.watch.elapsed();
			entry_.watch.stop();
			Registry::instance().pop(entry_.watch.elapsed() - before);
		}
	}
} // namespace tn::profile
