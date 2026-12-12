//
// compile_fail_dynamic_scope_name.cpp: must NOT compile.
//
// TN_PROFILE_SCOPE caches its entry on first use, so a name that changes at run time would
// silently record every call under the first name. Names must be string literals.
//
#include <string>

#include "tn/profile.hpp"

void f(const std::string& name)
{
	TN_PROFILE_SCOPE(name.c_str());
}
