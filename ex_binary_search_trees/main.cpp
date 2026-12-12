#include <iostream>
#include <fstream>
#include <cstdlib>
#include "common/timing.hpp"
#include "binary_search_tree.h"
#include <cassert>

using namespace std;
using binary_search_tree::BinarySearchTree;


int main()
{
	common::StopWatch w_insert, w_remove, w_find;
	BinarySearchTree<long long int, char> tree;

	constexpr int max_power = 6;
	long long int current_size = 0;

	cout << setw(17) << "size"
		<< setw(11) << "insertion"
		<< setw(11) << "search"
		<< setw(11) << "remove"
		<< endl;
	for (int power = 1; power <= max_power; power++)
	{
		const long long int size = (1LL << power) -1;

		// burn-in of some elements.
		for (long long int i = current_size; i < size; ++i)
			tree.insert(i *2, 'a');

		for (long long int i = 0; i < 100000; i++)
		{
			const long long int key = i*2 +1;
			w_insert.start();
			tree.insert(key, 'a');
			w_insert.stop();

			w_find.start();
			std::ignore = tree.find(key);
			w_find.stop();

			w_remove.start();
			std::ignore = tree.remove(key);
			w_remove.stop();
		}

		current_size = size;

		cout << setw(17) << size << " "
		<< scientific << setprecision(5)
		<< w_insert.get_average() << " "
		<< w_find.get_average() << " "
		<< w_remove.get_average() << " "
		<< endl;
	}

	cout << setw(17) << current_size << " " << tree.size() << endl;


	ofstream f("/Users/mattiaballico/Documents/Programmazione/Progetti/SDeA_implementations/ex_binary_search_trees/tree.dot");
	tree.export_dot(f);
	f.close();



	return 0;
}
