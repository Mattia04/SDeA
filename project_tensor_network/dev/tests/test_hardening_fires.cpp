//
// test_hardening_fires.cpp: the dev build bounds-checks standard containers.
//
// The index is out of range for the span but inside the array behind it, so the address
// sanitizer sees nothing wrong: only the standard library's own check can stop it.
//
#include <cstdio>
#include <span>

int main()
{
	int storage[8] = {};
	const std::span<int> first_three(storage, 3);
	volatile std::size_t index = 5; // volatile: the compiler cannot see the index is wrong
	std::printf("%d\n", first_three[index]);
	return 0;
}
