"""Conformance tests of the rule list-functions (docs/spec/builtins.md)."""

from ..live import live
from ._shared import (
    XS,
    K,
    accepted,
    compile_error,
    has_type,
    pytest,
    range_is,
    rule,
    value,
)

CONCAT = "(fn ((string a) (string x)) (concat a x))"
PLUS = "(fn ((real a) (real x)) (+ a x))"


@rule("list-functions")
class TestMap:
    def test_its_value(self):
        assert value("(list[int] v (map {1 2 3} (fn k (* 2 k))))", "v") == [2, 4, 6]
        assert value("(list[bool] v (map {1 2 3} (fn k (> k 1))))", "v") == [False, True, True]

    def test_its_items_have_the_result_type_of_f(self):
        has_type(K, f"(map {XS} (fn x (> x 1)))", "list[bool]")
        compile_error(f"{K} (list[real] v (map {XS} (fn x (> x 1))))")

    def test_none_is_added_when_t_has_none_and_the_parameter_does_not(self):
        decls = f"{K} (list[real|none] ys {{k none}})"
        compile_error(f"{decls} (list[real] v (map ys (fn x (* 2 x))))")
        accepted(f"{decls} (list[real|none] v (map ys (fn x (* 2 x))))")
        accepted(f"{decls} (list[real] v (map ys (fn ((real|none x)) (or? x 0))))")

    def test_an_item_that_is_none_gives_none(self):
        assert value("(list[real|none] v (map {1 none} (fn x (* 2 x))))", "v") == [2, None]

    def test_the_range_of_its_items_is_the_range_of_the_body_of_f(self):
        range_is(K, f"(. (map {XS} (fn x (* 2 x))) 0)", 2, 6)
        range_is(K, f"(. (map {XS} (fn x (- x 5))) 2)", -4, -2)


@rule("list-functions")
class TestWhereAndFirst:
    def test_where(self):
        assert value("(list[int] v (where {1 2 3} (fn k (> k 1))))", "v") == [2, 3]
        assert value("(list[int] v (where {1 2 3} (fn k (> k 5))))", "v") == []

    def test_where_keeps_the_item_type(self):
        range_is(K, f"(. (where {XS} (fn x (> x 1))) 0)", 1, 3)

    def test_f_evaluates_to_a_bool(self):
        compile_error(f"{K} (list[real] v (where {XS} (fn x x)))")

    def test_first(self):
        assert value("(int|none v (first {1 4 9} (fn ((int k)) (> k 3))))", "v") == 4
        # With a list known when compiling, it is an error (Rule none-for-known-arguments).
        found = "(int|none v (first xs (fn ((int k)) (> k 10))))"
        assert live(f"(list[int] xs {{1 4 9}}) {found}")["v"] is None

    def test_the_type_of_first_includes_none(self):
        has_type(K, f"(first {XS} (fn x (> x 0)))", "real|none")
        compile_error(f"{K} (real v (first {XS} (fn x (> x 0))))")

    def test_the_range_of_first_is_the_range_of_the_items(self):
        range_is(K, f"(first {XS} (fn x (> x 1)))", 1, 3)


@rule("list-functions")
class TestSorted:
    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(list[int] v (sorted {3 1 2} (fn k k)))", [1, 2, 3]),
            ("(list[int] v (sorted {3 1 2} (fn k (- k))))", [3, 2, 1]),
            (
                "(list[point] v (sorted {[1 0] [0 0] [1 1]} (fn p p.x)))",
                [(0, 0), (1, 0), (1, 1)],
            ),
        ],
    )
    def test_items_in_the_order_of_f_and_equal_keys_in_their_order(self, src, expected):
        assert value(src, "v") == expected

    def test_f_evaluates_to_a_real(self):
        compile_error("(list[int] v (sorted {1 2} (fn k (> k 1))))")
        compile_error("(list[int] v (sorted {2 1} (fn k 'a')))")

    def test_sorted_keeps_the_item_type(self):
        range_is(K, f"(. (sorted {XS} (fn x x)) 0)", 1, 3)


@rule("list-functions")
class TestReduce:
    def test_its_value(self):
        assert value(f"(real v (reduce {{1 2 3}} 0 {PLUS}))", "v") == 6
        assert value(f"(string v (reduce {{'a' 'b' 'c'}} '' {CONCAT}))", "v") == "abc"
        assert value(f"(string v (reduce {{'a' 'b' 'c'}} 'x' {CONCAT}))", "v") == "xabc"

    def test_an_empty_list_gives_start(self):
        assert value(f"(real v (reduce (as list[real] {{}}) 7 {PLUS}))", "v") == 7

    def test_its_type_is_the_type_of_start(self):
        f = "(fn ((string a) (real x)) (concat a 'x'))"
        has_type(K, f"(reduce {XS} '' {f})", "string")
        compile_error(f"{K} (real v (reduce {XS} '' {f}))")

    def test_its_range_is_the_range_of_its_type(self):
        range_is(K, f"(reduce {XS} 0 {PLUS})", None, None)


@rule("list-functions")
class TestCount:
    def test_its_value(self):
        assert value("(int v (count {3 1 2} (fn k (> k 1))))", "v") == 2
        assert value("(int v (count {3 1 2} (fn k (> k 5))))", "v") == 0

    def test_count_takes_f(self):
        compile_error("(int v (count {3 1 2}))")
        compile_error("(int v (count {3 1 2} (fn k k)))")

    def test_its_range_with_a_known_length(self):
        range_is(K, f"(count {XS} (fn x (> x 1)))", 0, 3, "int")

    def test_its_range_without_a_known_length(self):
        range_is("(list[real] ys {1 2})", "(count ys (fn x (> x 1)))", 0, None, "int")


@rule("list-functions")
class TestAnyAndAll:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(any {true false})", True),
            ("(any {false false})", False),
            ("(any (as list[bool] {}))", False),
            ("(all {true true})", True),
            ("(all {true false})", False),
            ("(all (as list[bool] {}))", True),
            ("(any {1 2} (fn k (> k 1)))", True),
            ("(any {1 2} (fn k (> k 2)))", False),
            ("(all {1 2} (fn k (> k 0)))", True),
            ("(all {1 2} (fn k (> k 1)))", False),
            ("(all (as list[int] {}) (fn k (> k 1)))", True),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(bool v {expr})", "v") is expected

    @pytest.mark.parametrize("f", ["any", "all"])
    def test_without_f_the_items_are_bools(self, f):
        compile_error(f"(bool v ({f} {{1 2}}))")
        has_type(K, f"({f} {{(> k 1) true}})", "bool")
