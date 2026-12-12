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
		TN_ASSERT(name.find_first_of(",\n") == std::string_view::npos, "scope names cannot contain ',' or newlines (CSV)");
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
		const Entry* e = find(name);
		return e ? e->watch.count() : 0;
	}

	double Registry::total_seconds(std::string_view name) const
	{
		const Entry* e = find(name);
		return e ? e->watch.elapsed() : 0.0;
	}

	double Registry::self_seconds(std::string_view name) const
	{
		const Entry* e = find(name);
		return e ? e->watch.elapsed() - e->child_seconds : 0.0;
	}

	void Registry::reset()
	{
		for (auto& [name, e] : entries_)
		{
			e.watch.reset();
			e.child_seconds = 0.0;
		}
	}

	void Registry::push(Entry& e)
	{
		if (active_.empty())
			e.top_level = true;
		else if (std::ranges::find(e.parents, active_.back()) == e.parents.end())
			e.parents.push_back(active_.back());
		active_.push_back(&e);
	}

	void Registry::pop(double seconds)
	{
		TN_ASSERT(!active_.empty(), "profile scope stack underflow");
		active_.pop_back();
		if (!active_.empty())
			active_.back()->child_seconds += seconds;
	}

	void Registry::write_csv(std::ostream& out) const
	{
		const auto old_flags = out.flags();
		const auto old_precision = out.precision();
		out << std::setprecision(9);
		out << "scope,parents,count,total_s,self_s,mean_s,stddev_s\n";
		for (const auto& [name, e] : entries_)
		{
			std::vector<std::string_view> parents;
			if (e.top_level) parents.emplace_back("(top)");
			for (const Entry* p : e.parents) parents.emplace_back(p->name);
			std::ranges::sort(parents);
			out << name << ',';
			for (std::size_t i = 0; i < parents.size(); ++i) out << (i ? "|" : "") << parents[i];
			out << ','
				<< e.watch.count() << ',' << e.watch.elapsed() << ','
				<< e.watch.elapsed() - e.child_seconds << ','
				<< e.watch.get_average() << ',' << e.watch.get_stddev() << '\n';
		}
		out.flags(old_flags);
		out.precision(old_precision);
	}

	ScopedTimer::ScopedTimer(Entry& e) noexcept : entry_(e)
	{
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
			// parent self time = parent total - sum of children totals.
			const double before = entry_.watch.elapsed();
			entry_.watch.stop();
			Registry::instance().pop(entry_.watch.elapsed() - before);
		}
	}
}
