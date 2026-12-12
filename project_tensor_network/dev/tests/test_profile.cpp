//
// test_profile.cpp: TN_PROFILE_SCOPE counts, recursion, self time and CSV export.
//
// Built in dev with TN_PROFILE defined for this target only, so the dev suite can exercise timers.
//
#include <cassert>
#include <cmath>
#include <sstream>
#include <string>

#include "common/timing.hpp"

#include "tn/profile.hpp"

using tn::profile::Registry;

namespace
{
	void work()
	{
		TN_PROFILE_SCOPE("work");
	}

	void recurse(int depth)
	{
		TN_PROFILE_SCOPE("recurse");
		if (depth > 0)
		{
			recurse(depth - 1);
		}
	}

	void spin(double seconds)
	{
		common::StopWatch w;
		w.start();
		while (w.elapsed_now() < seconds)
		{
		}
	}

	void test_counts()
	{
		Registry::instance().reset();
		work();
		work();
		assert(Registry::instance().count("work") == 2);
		assert(Registry::instance().count("unknown") == 0);
		assert(Registry::instance().total_seconds("unknown") == 0.0);
	}

	// Only the outermost scope of a name times; inner ones must not end it early.
	void test_profile_recursive()
	{
		Registry::instance().reset();
		recurse(3);
		assert(Registry::instance().count("recurse") == 1);
	}

	// Self time excludes directly nested scopes, so shares do not double-count.
	void test_profile_self_time()
	{
		Registry::instance().reset();
		{
			TN_PROFILE_SCOPE("outer");
			spin(0.002);
			{
				TN_PROFILE_SCOPE("inner");
				spin(0.010);
			}
		}
		const auto& r = Registry::instance();
		assert(r.self_seconds("inner") == r.total_seconds("inner"));
		assert(std::abs(r.self_seconds("outer") - (r.total_seconds("outer") - r.total_seconds("inner"))) <
		       1e-9);
		assert(r.self_seconds("outer") < r.self_seconds("inner"));
		assert(r.self_seconds("inner") >= 0.010);
	}

	void test_two_in_scope()
	{
		Registry::instance().reset();
		{
			TN_PROFILE_SCOPE("a");
			TN_PROFILE_SCOPE("b");
		}
		assert(Registry::instance().count("a") == 1 && Registry::instance().count("b") == 1);
	}

	void test_reset_keeps_entries()
	{
		work();
		Registry::instance().reset();
		assert(Registry::instance().count("work") == 0);
		work();
		assert(Registry::instance().count("work") == 1);
	}

	void test_csv()
	{
		Registry::instance().reset();
		{
			TN_PROFILE_SCOPE("outer");
			{
				TN_PROFILE_SCOPE("inner");
			}
		}
		std::ostringstream out;
		Registry::instance().write_csv(out);
		const std::string s = out.str();
		assert(s.starts_with("scope,parents,count,total_s,self_s,mean_s,stddev_s\n"));
		assert(s.find("\ninner,outer,1,") != std::string::npos);
		assert(s.find("\nouter,(top),1,") != std::string::npos);
	}

	void callee()
	{
		TN_PROFILE_SCOPE("callee");
	}
	void caller()
	{
		TN_PROFILE_SCOPE("caller");
		callee();
	}

	// A scope reached from several places lists every parent; no single-parent cycle.
	void test_parents_all_recorded()
	{
		Registry::instance().reset();
		caller(); // callee under caller; caller at top level
		{
			TN_PROFILE_SCOPE("top");
			callee(); // callee under top
		}
		std::ostringstream out;
		Registry::instance().write_csv(out);
		const std::string s = out.str();
		assert(s.find("\ncallee,caller|top,2,") != std::string::npos);
		assert(s.find("\ncaller,(top),1,") != std::string::npos);
	}
} // namespace

int main()
{
	test_counts();
	test_profile_recursive();
	test_profile_self_time();
	test_two_in_scope();
	test_reset_keeps_entries();
	test_csv();
	test_parents_all_recorded();
}
