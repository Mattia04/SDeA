// tn_sim: the simulation executable. Silent unless asked (see docs/design.md §4).
#include <iostream>
#include <string_view>
#include "tn/build_info.hpp"

int main(int argc, char** argv)
{
	for (int i = 1; i < argc; ++i)
	{
		if (std::string_view(argv[i]) == "--version")
		{
			std::cout << "tn_sim (" << tn::build_mode_name() << ")\n";
			return 0;
		}
	}
	return 0;
}
