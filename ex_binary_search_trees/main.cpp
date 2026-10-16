#include <iostream>
#include "common/timing.hpp"

using namespace std;

template <typename T>
class BinarySearchTree
{
	public:
	BinarySearchTree() = default;

	void insert(T x);
	void remove(T x);
	T search(T x);
};

int main()
{
	common::StopWatch sw;

	for (int i = 0; i < 1000; ++i)
	{
		sw.start();
		sw.stop();
	}

	cout << sw.get_average() << endl;
	cout << sw.get_stddev() << endl;

	return 0;
}
