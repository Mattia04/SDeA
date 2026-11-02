# AVL binary search tree

`binary_search_tree.h` provides `BinarySearchTree`, a self-balancing (AVL)
binary search tree that maps unique keys to values. Keys are ordered by a
strict weak ordering (the default is `std::less<>`). The implementation is
header-only and the class is in the `binary_search_tree` namespace.

An AVL tree maintains a height difference of at most one between the left and
right subtrees of every node. Consequently, lookup and single-key updates stay
`O(log n)`, even when keys are inserted in sorted order.

## Requirements

- C++20 or newer (the implementation uses concepts and ranges).
- A key type `T` and mapped-value type `S`.
- A comparator that provides a strict weak ordering for `T`.

The header includes its own standard-library dependencies, so it can be
included directly:

```cpp
#include "binary_search_tree.h"
```

## Quick start

```cpp
#include <iostream>
#include <string>
#include "binary_search_tree.h"

int main()
{
    BinarySearchTree<int, std::string> tree;

    tree.insert(3, "three");
    tree.insert(1, "one");
    tree.insert(2, "two");

    if (const std::string* value = tree.find(2))
        std::cout << *value << '\n';       // two

    std::cout << tree.size() << '\n';      // 3
    std::cout << tree.height() << '\n';    // AVL height (2)
}
```

The key is the ordering/search part of each node; the value is the associated
payload. Equivalent keys are duplicates, where equivalence means that neither
key compares less than the other. Duplicate insertion does not overwrite the
existing value.


## Core operations

### Insert values

```cpp
BinarySearchTree<int, std::string> users;

bool added = users.insert(10, "Ada");       // true
bool duplicate = users.insert(10, "Grace"); // false; value stays "Ada"

users.insert_or_assign(10, "Grace");        // replace existing value
users.insert_or_assign(20, "Linus");        // insert a new key
```

Use `try_emplace(key, constructor_arguments...)` when the value should be
constructed directly inside the tree. The arguments after the key are passed
to the value type's constructor, and are used only when the key is new:

```cpp
BinarySearchTree<int, std::pair<std::string, int>> objects;
objects.try_emplace(7, "answer", 42); // constructs pair<string, int>{"answer", 42}

// No value is constructed because key 7 already exists.
objects.try_emplace(7, "ignored", 0);   // returns false
```

This is particularly useful for values that cannot be copied:

```cpp
BinarySearchTree<int, std::unique_ptr<int>> pointers;
pointers.try_emplace(7, std::make_unique<int>(42));
```

Several pairs can be inserted at once. Existing keys are skipped:

```cpp
BinarySearchTree<int, std::string> scores;
scores.insert({{1, "low"}, {2, "medium"}, {3, "high"}});

std::vector<std::pair<int, std::string>> more{{4, "very high"}, {5, "maximum"}};
scores.insert_range(more);                  // copies lvalue elements
scores.insert_range(std::move(more));       // may move from an owning rvalue range
```

### Search and access

`find` returns a pointer to the stored value, or `nullptr` when the key is
absent. A non-const tree allows the value to be modified in place; keys cannot
be modified because changing one would violate ordering.

```cpp
if (std::string* value = scores.find(2))
    *value = "updated";

if (scores.contains(3))
    std::cout << *scores.find(3) << '\n';

if (auto value = scores.find_copy(99))
    std::cout << *value << '\n';
else
    std::cout << "not found\n";
```

`find_copy` returns `std::optional<S>` and is useful when the result must
remain independent of the tree. It requires a copy-constructible value.

### Remove values

Use `tree.erase(key)` when only success/failure matters, or `remove` when the
value should be returned:

```cpp
BinarySearchTree<int, std::string> tree;
tree.insert(1, "one");
tree.insert(2, "two");

bool erased = tree.erase(1);        // true: key 1 was found and removed
bool missing = tree.erase(99);      // false: key 99 was not present

if (auto old = tree.remove(2))
    std::cout << "removed: " << *old << '\n';
```

`remove` moves the value into the returned `std::optional`; it requires a
move-constructible value. `clear` removes all nodes while retaining the
comparator:

```cpp
tree.clear();
std::cout << tree.empty() << '\n';  // 1
```

### Size, height, and checks

```cpp
std::size_t count = tree.size();       // get_size() is an alias
bool empty = tree.empty();             // is_empty() is an alias
int h = tree.height();                 // empty tree: 0; one node: 1

bool valid_order = tree.is_valid_bst();
bool balanced = tree.is_balanced();
bool valid_heights = tree.heights_consistent();
bool valid_count = tree.size_consistent();
```

The last four methods are intended for tests and debugging. They do not
modify the tree.

## Custom ordering and heterogeneous lookup

Pass a comparator to the constructor when the natural ordering is not
appropriate:

```cpp
struct ReverseInt {
    bool operator()(int a, int b) const { return a > b; }
};

BinarySearchTree<int, std::string, ReverseInt> descending(ReverseInt{});
descending.insert(1, "one");
descending.insert(3, "three");
```

Transparent comparators can support searching with a type different from the
stored key. For example, `std::less<>` permits `std::string` keys to be
searched with `std::string_view`:

```cpp
BinarySearchTree<std::string, int> words;
words.insert("alpha", 1);

std::string_view query = "alpha";
if (const int* value = words.find(query))
    std::cout << *value << '\n';
words.erase(query);
```

The comparator must provide `is_transparent` and be callable in both
directions for heterogeneous `find`, `contains`, `erase`, and `remove`.

## Printing and visualizing the tree

For a quick text representation, print keys with the root first. Set the
second argument to show cached heights:

```cpp
tree.print_tree(std::cout, true);
```

To create a Graphviz diagram:

```cpp
#include <fstream>

std::ofstream dot_file("tree.dot");
tree.export_dot(dot_file);
dot_file.close();
```

Then render it with Graphviz:

```sh
dot -Tpng tree.dot -o tree.png
```

`export_dot` can limit output with `tree.export_dot(stream, max_depth)`.
`export_dot_shape` emits an unlabeled shape, and the overload accepting a
labeler can format custom labels. Left edges are red and right edges are blue.

The example tree generated for this directory is shown below:

![Example AVL tree](/Users/mattiaballico/Documents/Programmazione/Progetti/SDeA_implementations/ex_binary_search_trees/tree.png)

## Complexity and lifetime

For `n` stored pairs:

| Operation | Complexity |
|---|---:|
| `find`, `contains` | `O(log n)` |
| `insert`, `insert_or_assign`, `try_emplace` | `O(log n)` |
| `erase`, `remove` | `O(log n)` |
| `insert_range` with `k` elements | `O(k log(n + k))` |
| `size`, `empty`, `height` | `O(1)` |
| `clear`, copying | `O(n)` |
| printing/traversal | `O(n)` |

Copying a tree creates an independent deep copy when the key, value, and
comparator are copyable. Moving transfers ownership and leaves the source
empty. A pointer returned by `find` remains valid until its node is erased,
the tree is cleared or copy-assigned, or the tree is destroyed. Moving the
tree preserves the pointed-to node in the destination. The class is not
thread-safe for concurrent mutation.

## Timing plot

The measurements in `timings_plot.png` show insertion, removal, and search
times as the tree size grows. The lower part of the plot contains the tree
rearrangements: as the size increases, AVL rebalancing goes down up to
`10^5`; at `10^5` and larger there are no rearrangements. The axes use
different scales for search and for insertion/removal, as indicated by the
plot labels.

![Operation time versus tree size](/Users/mattiaballico/Documents/Programmazione/Progetti/SDeA_implementations/ex_binary_search_trees/timings_plot.png)
