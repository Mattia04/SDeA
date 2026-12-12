//
// main.cpp: tn_sim, the simulation executable. Silent unless asked (docs/design.md §4).
//
// Options:
//   --version            print the build mode
//   --profile-out <dir>  profile build only: where to write profile.csv with the timers at exit
//                        (default: profiles/<date>_<time>/ in the current directory)
//
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string_view>

#include "tn/build_info.hpp"
#include "tn/profile.hpp"

namespace
{
	int run()
	{
		TN_PROFILE_SCOPE("tn_sim");
		// Simulations are added in later milestones.
		return 0;
	}

#if defined(TN_PROFILE)
	/** @brief A new folder per run, profiles/<date>_<time>[_n], so runs never overwrite each other. */
	std::filesystem::path default_profile_dir()
	{
		const std::time_t now = std::time(nullptr);
		std::tm local{};
		localtime_r(&now, &local);
		char stamp[32];
		std::strftime(stamp, sizeof(stamp), "%Y-%m-%d_%H-%M-%S", &local);

		const std::filesystem::path base = std::filesystem::path("profiles") / stamp;
		std::filesystem::path dir = base;
		for (int n = 2; std::filesystem::exists(dir); ++n)
		{
			dir = base.string() + "_" + std::to_string(n);
		}
		return dir;
	}

	int write_profile(const std::filesystem::path& dir)
	{
		std::error_code ec;
		std::filesystem::create_directories(dir, ec);
		std::ofstream out(dir / "profile.csv");
		if (ec || !out)
		{
			std::cerr << "tn_sim: cannot write " << (dir / "profile.csv") << '\n';
			return 1;
		}
		tn::profile::Registry::instance().write_csv(out);
		std::cerr << "tn_sim: profile written to " << (dir / "profile.csv") << '\n';
		return 0;
	}
#endif
} // namespace

int main(int argc, char** argv)
{
	std::filesystem::path profile_dir;
	for (int i = 1; i < argc; ++i)
	{
		const std::string_view arg(argv[i]);
		if (arg == "--version")
		{
			std::cout << "tn_sim (" << tn::build_mode_name() << ")\n";
			return 0;
		}
		if (arg == "--profile-out" && i + 1 < argc)
		{
			if constexpr (!tn::profiling_enabled)
			{
				std::cerr << "tn_sim: --profile-out needs the profile build (this is "
				          << tn::build_mode_name() << ")\n";
				return 2;
			}
			profile_dir = argv[++i];
			continue;
		}
		std::cerr << "tn_sim: unknown option " << arg << '\n';
		return 2;
	}

	const int status = run();
#if defined(TN_PROFILE)
	if (write_profile(profile_dir.empty() ? default_profile_dir() : profile_dir) != 0)
	{
		return 1;
	}
#endif
	return status;
}
