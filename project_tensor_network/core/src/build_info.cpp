//
// build_info.cpp: name of the current build.
//
#include "tn/build_info.hpp"

namespace tn
{
	std::string_view build_mode_name() noexcept
	{
		switch (build_mode)
		{
		case BuildMode::dev:
			return "dev";
		case BuildMode::profile:
			return "profile";
		case BuildMode::sim:
			return "sim";
		}
		return "unknown";
	}
} // namespace tn
