//
// Created by Mattia Ballico on 30/10/2026.
//

#ifndef SDEA_BINARY_SEARCH_TREE_H
#define SDEA_BINARY_SEARCH_TREE_H

#include <algorithm>
#include <concepts>
#include <cstddef>
#include <cstdlib>
#include <functional>
#include <initializer_list>
#include <iostream>
#include <limits>
#include <memory>
#include <optional>
#include <ostream>
#include <ranges>
#include <sstream>
#include <stdexcept>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

namespace binary_search_tree_detail {

template <typename E>
concept pair_like = requires { typename std::tuple_size<std::remove_cvref_t<E>>::type; }
	&& std::tuple_size_v<std::remove_cvref_t<E>> == 2
	&& requires(E&& element) {
		std::get<0>(std::forward<E>(element));
		std::get<1>(std::forward<E>(element));
	};

template <typename Compare, typename T, typename K>
concept transparent_comparable = requires { typename Compare::is_transparent; }
	&& std::predicate<const Compare&, const K&, const T&>
	&& std::predicate<const Compare&, const T&, const K&>;

}

namespace binary_search_tree
{
	/**
	 * @brief Self-balancing (AVL) binary search tree mapping unique keys to values.
	 *
	 * BinarySearchTree stores (key, value) pairs ordered by a user supplied comparator.
	 * Nodes are owned through `std::unique_ptr`; copying is supported when the key, value and comparator
	 * are copyable. Keys are ordered by
	 * `Compare`, and two keys @f$a, b@f$ are considered *equivalent* (duplicates) when
	 * `!compare(a, b) && !compare(b, a)`. Only the first of several equivalent keys is stored.
	 *
	 * @tparam T       Key type. Must be movable or copyable.
	 * @tparam S       Mapped (value) type.
	 * @tparam Compare Strict weak ordering on `T` (defaults to `std::less<>`).
	 *
	 * @par Ownership and lifetime
	 * Copying a tree makes an independent deep copy when its key, value and comparator are copyable.
	 * Pointers returned by `find()` remain valid until their node is erased, the tree is cleared,
	 * its contents are replaced by copy assignment, or it is destroyed. Moving a tree transfers
	 * ownership of its nodes, so pointers into the source continue to refer to those nodes in the
	 * destination.
	 *
	 * @par Complexity summary
	 * For a tree containing `n` elements, AVL lookup and single-key mutation operations take
	 * `O(log n)` time. Inserting a range of `k` elements takes `O(k log(n + k))` time. Size,
	 * emptiness, and height queries take `O(1)` time; clearing, copying, and consistency checks take
	 * `O(n)` time. Traversal and printing take `O(n)` time, excluding callback and stream costs. DOT
	 * export takes time proportional to the nodes emitted, excluding label formatter and stream costs;
	 * `max_depth` can limit the emitted portion of the tree.
	 *
	 *
	 * @par Example
	 * Here is a brief example:
	 * @code
	 * BinarySearchTree<int, std::string> tree;
	 * tree.insert(3, "three");
	 * tree.insert({{1, "one"}, {2, "two"}});
	 * if (const std::string* v = tree.find(2)) std::cout << *v;   // "two"
	 * @endcode
	 *
	 * @note Not thread-safe: concurrent readers are fine, but any insertion/removal/erase needs external synchronization.
	 */
	template <typename T, typename S, typename Compare = std::less<>>
	requires std::strict_weak_order<const Compare&, const T&, const T&>
	class BinarySearchTree
	{
	private:
		/**
		 * @brief Internal tree node: key, mapped value, cached subtree height and owning child links.
		 *
		 * `height` is the number of nodes on the longest downward path starting at this node
		 * (leaf = 1). It is cached and must be refreshed with `update_height()` after any change
		 * to the children.
		 */
		struct Node
		{
			/// @brief Construct a node from a key and the arguments of the value.
			/// @tparam Key  Type of the key argument (convertible to `T`).
			/// @tparam Args Types of the arguments forwarded to the constructor of `S`.
			/// @param k    Key to store.
			/// @param args Arguments forwarded to the constructor of the value.
			template <typename Key, typename... Args>
			explicit Node(Key&& k, Args&&... args)
				: key(std::forward<Key>(k)), value(std::forward<Args>(args)...)
			{}


			T key;								///< Ordering key
			S value;							///< Mapped value.
			int height = 1;						///< Cached height of the subtree rooted here.
			std::unique_ptr<Node> left, right; 	///< Owning links to the left (smaller) / right (larger) child.
		};
		using Link = std::unique_ptr<Node>;

		struct Ancestor
		{
			Link* link;
			int old_height;
		};

	public:
		// ------------------------------------------------------- main components
		/// @brief Construct an empty tree using a default-constructed comparator.
		/// @pre `Compare` is default-initializable.
		/// @post `is_empty() == true`, `height() == 0`.
		BinarySearchTree() requires std::default_initializable<Compare> = default;

		/// @brief Construct an empty tree using the given comparator.
		/// @param compare Strict weak ordering used for every key comparison (the comparator is moved into the tree).
		/// Useful for stateful comparators or lambdas.
		explicit BinarySearchTree(Compare compare)
			noexcept(std::is_nothrow_move_constructible_v<Compare>)
			: compare_(std::move(compare))
		{}

		/// @brief Deep-copy constructor, available when keys, values and the comparator are copyable.
		BinarySearchTree(const BinarySearchTree& other)
			requires std::is_copy_constructible_v<T> && std::is_copy_constructible_v<S>
				&& std::is_copy_constructible_v<Compare>
			: compare_(other.compare_), root_(clone(other.root_)), size_(other.size_)
		{}
		BinarySearchTree(const BinarySearchTree&)
			requires (!(std::is_copy_constructible_v<T> && std::is_copy_constructible_v<S>
				&& std::is_copy_constructible_v<Compare>)) = delete;

		/// @brief Copy assignment via a deep copy; requires a nothrow-copy-assignable comparator.
		BinarySearchTree& operator=(const BinarySearchTree& other)
			requires std::is_copy_constructible_v<T> && std::is_copy_constructible_v<S>
				&& std::is_copy_constructible_v<Compare> && std::is_nothrow_copy_assignable_v<Compare>
		{
			if (this != &other) {
				Link copied_root = clone(other.root_);
				Compare copied_compare(other.compare_);
				compare_ = copied_compare;
				root_ = std::move(copied_root);
				size_ = other.size_;
			}
			return *this;
		}
		BinarySearchTree& operator=(const BinarySearchTree&)
			requires (!(std::is_copy_constructible_v<T> && std::is_copy_constructible_v<S>
				&& std::is_copy_constructible_v<Compare> && std::is_nothrow_copy_assignable_v<Compare>)) = delete;

		/// @brief Move constructor: steals the nodes and comparator from `other`.
		///
		/// @param other Source tree; it is empty after the move, with a valid but unspecified comparator.
		/// @note Pointers previously returned by `find()` on `other` stay valid and now refer into `*this`.
		/// @pre `Compare` is nothrow move-constructible.
		BinarySearchTree(BinarySearchTree&& other) noexcept(std::is_nothrow_move_constructible_v<Compare>)
			requires std::is_nothrow_move_constructible_v<Compare>
			: compare_(std::move(other.compare_)), root_(std::move(other.root_)),
			  size_(std::exchange(other.size_, 0))
		{}

		/// @brief Move assignment: destroy the current content, then steal that of `other`.
		///
		/// Self-assignment is a no-op. Runs in @f$O(n)@f$ for the destruction of the old content.
		///
		/// @param other Source tree. After the call it is empty with a valid but unspecified comparator.
		/// @returns Reference to `*this`.
		/// @post `other.is_empty() == true`.
		/// @pre `Compare` is nothrow move-assignable.
		BinarySearchTree& operator=(BinarySearchTree&& other) noexcept
			requires std::is_nothrow_move_assignable_v<Compare>
		{
			if (this != &other) {
				compare_ = std::move(other.compare_);
				root_ = std::move(other.root_);
				size_ = std::exchange(other.size_, 0);
			}
			return *this;
		}

		/// @brief Destroy the tree and every stored key/value (O(n)).
		~BinarySearchTree() = default;

		/// @brief Number of stored (key, value) pairs.
		[[nodiscard]] std::size_t get_size() const { return size_; }
		[[nodiscard]] std::size_t size() const { return size_; }

		/// @brief Check whether the tree contains no elements.
		[[nodiscard]] bool is_empty() const { return size_ == 0; }
		[[nodiscard]] bool empty() const { return size_ == 0; }

		/// @brief Remove every element while retaining the current comparator.
		void clear() noexcept
		{
			root_.reset();
			size_ = 0;
		}

		/// @brief Tree height (empty = 0, single node = 1).
		[[nodiscard]] int height() const { return stored_height(root_); }

		// ---------------------------------------------------------------- lookup
		/// @brief Find a value, or return nullptr if absent.
		/// The returned pointer remains valid until its node is erased, the tree is cleared, its contents
		/// are replaced by copy assignment, or it is destroyed. Moving the tree transfers the node and
		/// preserves the pointer.
		/// The pointed-to value may be modified in place (the key cannot be).
		[[nodiscard]] S* find(const T& key)
		{
			return const_cast<S*>(std::as_const(*this).find(key));
		}

		/// @brief Const overload of find(): pointer to a read-only value, or nullptr if absent.
		[[nodiscard]] const S* find(const T& key) const
		{
			const Node* n = find_node(key);
			return n ? &n->value : nullptr;
		}

		template <typename K>
			requires binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		[[nodiscard]] S* find(const K& key)
		{
			return const_cast<S*>(std::as_const(*this).find(key));
		}

		template <typename K>
			requires binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		[[nodiscard]] const S* find(const K& key) const
		{
			const Node* n = find_node(key);
			return n ? &n->value : nullptr;
		}

		/// @brief Return a copied value snapshot, or `std::nullopt` if the key is absent.
		/// Unlike `find()`, the result remains valid after its node is erased.
		[[nodiscard]] std::optional<S> find_copy(const T& key) const requires std::is_copy_constructible_v<S>
		{
			if (const S* value = find(key)) return *value;
			return std::nullopt;
		}

		template <typename K>
			requires std::is_copy_constructible_v<S>
				&& binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		[[nodiscard]] std::optional<S> find_copy(const K& key) const
		{
			if (const S* value = find(key)) return *value;
			return std::nullopt;
		}

		/// @brief Check whether a key (or an equivalent one) is stored.
		[[nodiscard]] bool contains(const T& key) const { return find(key) != nullptr; }
		template <typename K>
			requires binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		[[nodiscard]] bool contains(const K& key) const { return find(key) != nullptr; }

		/// @brief Insert one (key, value) pair if the key is not already present.
		/// @param key   Key to insert. The by-value parameter is used to construct a node if inserted.
		/// @param value Value to associate with the key. The by-value parameter is used to construct a node if inserted.
		/// @return `true` if a new node was created, `false` if an equivalent key already exists;
		///         in that case the existing value is NOT overwritten.
		/// Keys equivalent under Compare are duplicates. On duplicates, the tree does not use either
		/// parameter to construct a node; arguments used to initialize these by-value parameters may
		/// already have been moved or copied by the call. `std::move_if_noexcept` may copy into a node.
		/// @complexity O(log n).
		bool insert(T key, S value)
		{
			return try_emplace(std::move_if_noexcept(key), std::move_if_noexcept(value));
		}

		/// @brief Insert a key, or replace the value for an equivalent existing key.
		/// @return `true` when a new key was inserted, `false` when an existing value was overwritten.
		template <typename... Args>
			requires std::constructible_from<S, Args...> && std::is_assignable_v<S&, S&&>
		bool insert_or_assign(T key, Args&&... args)
		{
			if (S* existing = find(key)) {
				S replacement(std::forward<Args>(args)...);
				*existing = std::move(replacement);
				return false;
			}
			return try_emplace(std::move(key), std::forward<Args>(args)...);
		}

		/// @brief Insert a key and construct its value in place only if the key is not already present.
		/// @tparam Args Types of the arguments forwarded to the constructor of `S`.
		/// @param key  Key to insert (the by-value parameter is moved or copied into a new node).
		/// @param args Arguments forwarded to the constructor of `S` only when a node is created.
		/// @return `true` if inserted, `false` if an equivalent key was already present.
		/// @warning When a node is created, `key` is moved or copied into it and `args` are forwarded
		/// to the value constructor. An rvalue argument used to initialize the by-value `key` may have
		/// already been moved from on entry; do not rely on moved-from arguments afterwards.
		template <typename... Args>
			requires std::constructible_from<S, Args...>
		bool try_emplace(T key, Args&&... args)
		{
			const bool inserted = insert_impl(root_, key, std::forward<Args>(args)...);
			if (inserted) ++size_;
			return inserted;
		}

		/// @brief Insert pairs from braces, moving from the temporary pair elements.
		/// Example: `tree.insert({{1, "a"}, {2, "b"}});`. Pairs whose key is already present are skipped.
		/// @tparam N Number of pairs (deduced).
		/// @param items  Temporary array of pairs; its elements are moved from.
		template <std::size_t N>
		void insert(std::pair<T, S> (&&items)[N])
		{
			insert_range(std::move(items));
		}

		/// @brief Insert a named initializer_list; its const elements are necessarily copied.
		/// @tparam R Type of the list (must be a `std::initializer_list<std::pair<T, S>>`, possibly cv/ref-qualified).
		/// @param items The list of pairs to insert; duplicate keys are skipped.
		template <typename R>
			requires std::same_as<std::remove_cvref_t<R>, std::initializer_list<std::pair<T, S>>>
		void insert(R&& items)
		{
			insert_range(items);
		}

		/// @brief Empty-brace convenience (`tree.insert({})`); does nothing.
		/// Exists only to disambiguate `insert({})` between the other overloads.
		void insert(std::nullptr_t) {}

		/// @brief Insert every pair-like element (structured-bindable into key, value) of a range.
		/// Lvalue elements are copied. Elements yielded by value, or by an owning rvalue range, are moved;
		/// rvalue views over lvalue storage do not move from their referenced elements.
		/// @tparam R Input range type whose elements are pair-like (`std::pair`, `std::tuple` of 2, ...).
		/// @param range Range of `[key, value]` elements.
		template <std::ranges::input_range R>
			requires binary_search_tree_detail::pair_like<std::ranges::range_reference_t<R>>
		void insert_range(R &&range)
		{
			for (auto&& [k, v] : range) {
				if constexpr (!std::is_lvalue_reference_v<std::ranges::range_reference_t<R>>
					|| (!std::is_lvalue_reference_v<R&&> && !std::ranges::borrowed_range<R>))
					this->try_emplace(std::move_if_noexcept(k), std::move_if_noexcept(v));
				else
					this->try_emplace(k, v);
			}
		}

		/// @brief Remove a key without moving or returning its value.
		///
		/// @param key Key to remove.
		/// @return `true` if the key was found and removed, `false` if it was absent.
		/// @warning pointers to the removed element become invalid, the other pointers stay valid.
		bool erase(const T& key)
		{
			std::vector<Ancestor> ancestors;
			Link* target = locate(key, &ancestors);
			if (!target) return false;
			erase_found(*target, ancestors);
			return true;
		}

		template <typename K>
			requires binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		bool erase(const K& key)
		{
			std::vector<Ancestor> ancestors;
			Link* target = locate(key, &ancestors);
			if (!target) return false;
			erase_found(*target, ancestors);
			return true;
		}

		/// @brief Remove a key and return its value, or std::nullopt when absent.
		/// @param key Key to remove.
		/// @return The moved-out value, or `std::nullopt` if the key was not found.
		/// @pre `S` is move-constructible (enforced by a requires-clause).
		std::optional<S> remove(const T& key) requires std::is_move_constructible_v<S>
		{
			std::vector<Ancestor> ancestors;
			Link* target = locate(key, &ancestors);
			if (!target) return std::nullopt;

			std::optional<S> out(std::in_place, std::move((*target)->value));
			erase_found(*target, ancestors);
			return out;
		}

		// this is not duplicate code, this is heterogeneous overload.
		/// @brief Remove a key and return its value, or std::nullopt when absent.
		/// @param key Key to remove.
		/// @return The moved-out value, or `std::nullopt` if the key was not found.
		/// @pre `S` is move-constructible (enforced by a requires-clause).
		template <typename K>
			requires std::is_move_constructible_v<S>
				&& binary_search_tree_detail::transparent_comparable<Compare, T, K>
				&& (!std::same_as<std::remove_cvref_t<K>, T>)
		std::optional<S> remove(const K& key)
		{
			std::vector<Ancestor> ancestors;
			Link* target = locate(key, &ancestors);
			if (!target) return std::nullopt;

			std::optional<S> out(std::in_place, std::move((*target)->value));
			erase_found(*target, ancestors);
			return out;
		}

		// -------------------------------------------------------------- printing

		/// @brief Print the tree structure (root on top, L/R children below).
		/// Missing children of a node having at least one child are shown as a dot.
		/// An empty tree prints `(empty tree)`.
		/// @param os          Output stream (defaults to `std::cout`).
		/// @param show_height If true, append `(h=<height>)` after each key.
		/// @pre `operator<<(std::ostream&, const T&)` exists.
		/// @see export_dot()
		void print_tree(std::ostream& os = std::cout, bool show_height = false) const
			requires requires(std::ostream& out, const T& key) { out << key; }
{
	if (!root_) {
		os << "(empty tree)\n";
		return;
	}
	os << root_->key;
	if (show_height) os << " (h=" << root_->height << ')';
	os << '\n';
	print_subtree(os, root_.get(), "", show_height);
}

		/// @brief Write the tree in Graphviz DOT format (iterative, safe for huge trees).
		/// Left edges are red, right edges blue; invisible placeholder nodes keep a lone child on the
		/// correct side.
		/// @param os        Output stream receiving the DOT text.
		/// @param max_depth Nodes deeper than this are not emitted (root has depth 0).
		///
		/// @note To render, use: `dot -Tsvg <filename> -o <outputname>.svg`.
		void export_dot(std::ostream& os,
						std::size_t max_depth = std::numeric_limits<std::size_t>::max()) const
			requires requires(std::ostream& out, const T& key) { out << key; }
{
	export_dot_impl(os, max_depth, true, [](std::ostream& out, const T& key) { out << key; });
}

		/// @brief Write DOT using built-in labels or unlabeled shape points.
		/// @param os Output stream receiving the DOT text.
		/// @param max_depth Nodes deeper than this are not emitted (root has depth 0).
		/// @param labels If false, output shape points without key labels.
		void export_dot(std::ostream& os, std::size_t max_depth, bool labels) const
			requires requires(std::ostream& out, const T& key) { out << key; }
{
	if (labels)
		export_dot_impl(os, max_depth, true, [](std::ostream& out, const T& key) { out << key; });
	else
		export_dot_shape(os, max_depth);
}

		/// @brief Write an unlabeled DOT shape; available regardless of key printability.
		/// @param os Output stream receiving the DOT text.
		/// @param max_depth Nodes deeper than this are not emitted (root has depth 0).
		void export_dot_shape(std::ostream& os,
							  std::size_t max_depth = std::numeric_limits<std::size_t>::max()) const
		{
			export_dot_impl(os, max_depth, false, [](std::ostream&, const T&) {});
		}

		/// @brief Write the tree in Graphviz DOT format using a custom label formatter.
		/// @tparam Labeler Callable invocable as `labeler(std::ostream&, const T&)`.
		/// @param os        Output stream.
		/// @param max_depth Nodes deeper than this are not emitted (root has depth 0).
		/// @param labeler   Callable `labeler(std::ostream&, const T& key)` writing the node label;
		///                  the output is escaped for DOT automatically.
		template <typename Labeler>
			requires std::invocable<Labeler&, std::ostream&, const T&>
		void export_dot(std::ostream& os, std::size_t max_depth, Labeler&& labeler) const
		{
			export_dot_impl(os, max_depth, true, std::forward<Labeler>(labeler));
		}

		// -------------------------------------------------------- debug / checks
		/// @brief Verify that the BST ordering holds everywhere (strictly increasing in-order keys).
		/// @note Intended for tests/debugging.
		/// @returns `true` if every node respects the comparator ordering.
		[[nodiscard]] bool is_valid_bst() const { return check_bst(root_.get(), nullptr, nullptr, compare_); }

		/// @brief AVL property: |h(left) - h(right)| <= 1 at every node.
		/// Heights are recomputed from scratch, so the check does not trust the cached `Node::height`.
		/// @note Intended for tests/debugging.
		/// @returns `true` if every node is balanced.
		[[nodiscard]] bool is_balanced() const { return true_height(root_.get()) >= 0; }

		/// @brief Check that every stored `Node::height` equals the true height.
		/// @note Intended for tests/debugging.
		/// @returns `true` if all cached heights are correct.
		[[nodiscard]] bool heights_consistent() const { return consistent_height(root_.get()) >= 0; }

		/// @brief Check the stored count against the number of reachable nodes.
		/// @note Intended for tests/debugging.
		/// @returns `true` if `get_size()` equals the number of nodes reachable from the root.
		[[nodiscard]] bool size_consistent() const { return count_nodes(root_.get()) == size_; }

	private:
		// ------------------------------------------------------------- search
		template <typename K>
		const Node* find_node(const K& key) const
		{
			const Node* node = root_.get();
			while (node) {
				if (compare_(key, node->key)) node = node->left.get();
				else if (compare_(node->key, key)) node = node->right.get();
				else return node;
			}
			return nullptr;
		}

		/// @note [developers] Find the link that owns the node equivalent to `key`.
		/// @param key  Key to search for.
		/// @param path Optional output: every occupied link visited from the root, in order.
		/// @return Address of the owning link (so the caller can unlink it), or nullptr if absent.
		template <typename K>
		Link* locate(const K& key, std::vector<Ancestor>* path = nullptr)
		{
			Link* link = &root_;
			if (path) path->reserve(static_cast<std::size_t>(height()));
			while (*link) {
				if (path) path->push_back({link, (*link)->height});
				if (compare_(key, (*link)->key)) link = &(*link)->left;
				else if (compare_((*link)->key, key)) link = &(*link)->right;
				else return link;
			}
			return nullptr;
		}

		// ------------------------------------------------------------- AVL machinery
		/// @note [developers] Cached height of the subtree.
		/// @param n Link to the subtree root (may be null).
		/// @returns `n->height`, or 0 if `n` is null.
		static int stored_height(const Link& n) { return n ? n->height : 0; }

		/// @note [developers] Recompute `n.height` from its children's cached heights.
		/// @warning Children must already be up to date.
		/// @param n Node whose `height` is refreshed.
		static void update_height(Node &n) { n.height = 1 + std::max(stored_height(n.left), stored_height(n.right)); }

		/// @note [developers] Balance factor b = h(right) - h(left); AVL requires b in [-1, 1].
		/// In a valid AVL tree b in \{-1, 0, +1\}; transiently it can reach +/-2 before `rebalance()`.
		/// @param n Node to inspect.
		/// @pre Node's childrens must be up to date.
		/// @returns Positive if right-heavy, negative if left-heavy, zero if balanced.
		static int balance_factor(const Node &n) { return stored_height(n.right) - stored_height(n.left); }

		/*
			z                 y
		   / \               / \
		  y   D    ──►      x   z
		 / \                   / \
		x   C                 C   D
		*/
		/// @brief [developers] Right rotation around `link`.
		/// @param link Link owning the old root `z`.
		/// @pre requires `link->left != nullptr`.
		/// @post `link` owns `y`, the former left child.
		static void rotate_right(Link &link)
		{
			Link z = std::move(link);       // old root
			Link y = std::move(z->left);    // new root
			z->left  = std::move(y->right); // C changes parent: y -> z
			y->right = std::move(z);        // z becomes the right child of y
			update_height(*y->right);					// z first (it is now lower)...
			update_height(*y);                         // ...then y
			link = std::move(y);
		}

		/* Mirror image of rotate_right.
			 z                     y
			/ \                   / \
		   A   y        ──►      z   x
			  / \               / \
			 B   x             A   B
		*/
		/// @brief [developers] Left rotation around `link`.
		/// @param link Link owning the old root `z`.
		/// @pre requires `link->right != nullptr`.
		/// @post `link` owns `y`, the former right child.
		static void rotate_left(Link &link)
		{
			Link z = std::move(link);
			Link y = std::move(z->right);
			z->right = std::move(y->left);
			y->left  = std::move(z);
			update_height(*y->left);
			update_height(*y);
			link = std::move(y);
		}

		/// @note [developers] Restore the AVL property at `link`, assuming both subtrees are already AVL
		/// and differ in height by at most 2. Also refreshes link->height.
		/// Handles LL and RR (single rotation) and LR and RL (double rotation).
		/// @param link Non-null link owning the node to rebalance.
		/// @pre assumes both subtrees are already AVL.
		/// @post `|balance_factor| <= 1` at `link` and the heights of the affected nodes are correct.
		static void rebalance(Link &link)
		{
			update_height(*link);
			const int b = balance_factor(*link);

			if (b > 1) {															// right-heavy
				if (balance_factor(*link->right) < 0) rotate_right(link->right); // RL: straighten first
				rotate_left(link);												// RR (or 2nd step of RL)
			} else if (b < -1) {													// left-heavy
				if (balance_factor(*link->left) > 0) rotate_left(link->left);    // LR: straighten first
				rotate_right(link);												// LL (or 2nd step of LR)
			}
		}

		/// @note [developers] Iterative insertion with bottom-up path rebalancing.
		/// @tparam Args Types of the arguments forwarded to the constructor of the value.
		/// @param link Subtree to insert into.
		/// @param key  Key to insert; moved into the new node only if the key is absent.
		/// @param args Arguments forwarded to the constructor of the value (only if inserted).
		/// @return true if a node was added (the caller then increments size_).
		template <typename... Args>
		bool insert_impl(Link& link, T& key, Args&&... args)
		{
			std::vector<Ancestor> path;
			path.reserve(static_cast<std::size_t>(height()));
			Link* current = &link;
			while (*current) {
				path.push_back({current, (*current)->height});
				if (compare_(key, (*current)->key)) current = &(*current)->left;
				else if (compare_((*current)->key, key)) current = &(*current)->right;
				else return false;
			}

			*current = std::make_unique<Node>(std::move_if_noexcept(key), std::forward<Args>(args)...);
			rebalance_ancestors(path);
			return true;
		}

		/// @note [developers] Detach and return the minimum node of the subtree at `link`
		/// (the subtree is rebalanced on the way back up).
		/// The detached node is replaced in the tree by its right child.
		/// @param link Non-null link to the subtree whose minimum is removed.
		/// @returns Ownership of the detached minimum node.
		static Link take_min(Link& link)
		{
			if (!link->left) {
				Link m = std::move(link);
				link = std::move(m->right);
				return m;
			}
			Link m = take_min(link->left);
			rebalance(link);
			return m;
		}

		/// @note [developers] Unlink the node owned by `link` and destroy it. With two children it is
		/// replaced by its in-order successor (via take_min).
		static void erase_node(Link& link)
		{
			if (!link->left) {
				link = std::move(link->right);
			} else if (!link->right) {
				link = std::move(link->left);
			} else {
				Link successor = take_min(link->right);
				successor->left = std::move(link->left);
				successor->right = std::move(link->right);
				link = std::move(successor);
			}
		}

		/// @note [developers] Rebalance a mutation path bottom-up, stopping when its height is unchanged.
		static void rebalance_ancestors(const std::vector<Ancestor>& path)
		{
			for (auto it = path.rbegin(); it != path.rend(); ++it) {
				if (*it->link) rebalance(*it->link);
				if (stored_height(*it->link) == it->old_height) break;
			}
		}

		void erase_found(Link& target, const std::vector<Ancestor>& ancestors)
		{
			erase_node(target);
			rebalance_ancestors(ancestors);
			--size_;
		}

		// ------------------------------------------------------- debug & helpers
		static Link clone(const Link& source)
		{
			if (!source) return nullptr;
			Link copy = std::make_unique<Node>(source->key, source->value);
			copy->height = source->height;
			copy->left = clone(source->left);
			copy->right = clone(source->right);
			return copy;
		}

		/// @brief Implementation of the DOT export (iterative pre-order walk with an explicit stack).
		/// Nodes get consecutive ids `n0, n1, ...` (root = `n0`). When a node has exactly one child, an
		/// invisible dummy node/edge is emitted on the missing side so that the child is drawn left or right correctly.
		/// @tparam Labeler Callable invocable as `labeler(std::ostream&, const T&)`.
		/// @param os        Output stream receiving the DOT text.
		/// @param max_depth Nodes deeper than this are not emitted (root has depth 0).
		/// @param labels    If `false`, nodes are drawn as small unlabeled points and `labeler` is unused.
		/// @param labeler   Label formatter for the keys.
		template <typename Labeler>
		void export_dot_impl(std::ostream& os, std::size_t max_depth, const bool labels, Labeler&& labeler) const
		{
			os << "digraph BST {\n"
				  "  ordering=out;\n"
				  "  node [shape=circle, fontsize=10];\n"
				  "  edge [arrowsize=0.5];\n";
			if (!root_) { os << "}\n"; return; }

			struct Item { const Node* node; std::size_t id, depth; };
			std::vector<Item> stack{{root_.get(), 0, 0}};
			std::size_t next_id = 1;
			while (!stack.empty()) {
				const Item item = stack.back();
				stack.pop_back();
				if (labels) {
					os << "  n" << item.id << " [label=\"";
					write_dot_label(os, item.node->key, labeler);
					os << "\"];\n";
				} else {
					os << "  n" << item.id << " [shape=point, width=0.05, label=\"\"];\n";
				}
				if (item.depth >= max_depth) continue;

				const Node* children[2] = {item.node->left.get(), item.node->right.get()};
				const char* side[2] = {"L", "R"};
				const bool one_child = (children[0] != nullptr) != (children[1] != nullptr);
				for (int i = 0; i < 2; ++i) {
					if (children[i]) {
						const std::size_t child_id = next_id++;
						os << "  n" << item.id << " -> n" << child_id
						   << " [color=" << (i == 0 ? "\"#d62728\"" : "\"#1f77b4\"") << "];\n";
						stack.push_back({children[i], child_id, item.depth + 1});
					} else if (one_child) {
						os << "  n" << item.id << side[i] << " [style=invis, shape=point, width=0];\n"
						   << "  n" << item.id << " -> n" << item.id << side[i] << " [style=invis];\n";
					}
				}
			}
			os << "}\n";
		}

		// [developers] Render the label via `labeler` into a buffer, then escape characters that are
		// special inside a DOT quoted string (quote, backslash, newlines).
		template <typename Labeler>
		static void write_dot_label(std::ostream& os, const T& key, Labeler& labeler)
		{
			std::ostringstream text;
			std::invoke(labeler, text, key);
			for (const char ch : text.str()) {
				switch (ch) {
				case '"': os << "\\\""; break;
				case '\\': os << "\\\\"; break;
				case '\n': os << "\\n"; break;
				case '\r': os << "\\r"; break;
				default: os << ch; break;
				}
			}
		}

		/// [developers] Recursive helper of print_tree(): prints the children of `n` using box-drawing
		/// prefixes; `prefix` is the indentation accumulated from the ancestors. Leaves print nothing.
		static void print_subtree(std::ostream &os, const Node *n, const std::string &prefix, bool show_height)
		{
			if (!n->left && !n->right) return;
			const Node *kid[2] = {n->left.get(), n->right.get()};
			const char *tag[2] = {"L: ", "R: "};
			for (int i = 0; i < 2; ++i) {
				const bool last = (i == 1);
				os << prefix << (last ? "└── " : "├── ") << tag[i];
				if (kid[i]) {
					os << kid[i]->key;
					if (show_height) os << " (h=" << kid[i]->height << ')';
					os << '\n';
					print_subtree(os, kid[i], prefix + (last ? "    " : "│   "), show_height);
				} else {
					os << "·\n";
				}
			}
		}

		/// @brief Recursively verify the BST ordering of a subtree using exclusive bounds.
		/// Every key in the subtree must satisfy `lo < key < hi` under `compare` (a null bound means unbounded).
		/// @param n       Root of the subtree to check (may be null: trivially valid).
		/// @param lo      Exclusive lower bound inherited from the ancestors, or `nullptr`.
		/// @param hi      Exclusive upper bound inherited from the ancestors, or `nullptr`.
		/// @param compare Comparator defining the order.
		/// @returns `true` if the subtree respects the BST order within `(lo, hi)`.
		static bool check_bst(const Node *n, const T *lo, const T *hi, const Compare& compare)
		{
			if (!n) return true;
			if (lo && !compare(*lo, n->key)) return false;
			if (hi && !compare(n->key, *hi)) return false;
			return check_bst(n->left.get(), lo, &n->key, compare)
				&& check_bst(n->right.get(), &n->key, hi, compare);
		}

		/// @note [developers] Recomputes heights from scratch. Returns the true height, or -1 if some node
		/// violates |b| <= 1.
		static int true_height(const Node *n)
		{
			if (!n) return 0;

			const int l = true_height(n->left.get());
			const int r = true_height(n->right.get());

			if (l < 0 || r < 0) return -1;
			if (std::abs(l - r) > 1) return -1;

			return 1 + std::max(l, r);
		}

		/// [developers] One post-order pass returns the actual height or -1 on a cached mismatch.
		static int consistent_height(const Node* n)
		{
			if (!n) return 0;
			const int left_height = consistent_height(n->left.get());
			const int right_height = consistent_height(n->right.get());
			if (left_height < 0 || right_height < 0) return -1;
			const int expected = 1 + std::max(left_height, right_height);
			return n->height == expected ? expected : -1;
		}

		/// [developers] Count the nodes reachable from `n` by recursion. O(n).
		static std::size_t count_nodes(const Node* n)
		{
			return n ? 1 + count_nodes(n->left.get()) + count_nodes(n->right.get()) : 0;
		}

		Compare compare_;               ///< [developers] Strict weak ordering used for all comparisons.
		Link root_;                     ///< [developers] Root link; null when the tree is empty.
		std::size_t size_ = 0;          ///< [developers] Node count; updated only by public modifiers.
	};
}

#endif //SDEA_BINARY_SEARCH_TREE_H
