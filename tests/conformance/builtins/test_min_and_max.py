"""Conformance tests of the rule min-and-max (docs/spec/builtins.md)."""

from hypothesis import given
from hypothesis import strategies as st

from ..live import live
from ..support import examples
from ._shared import (
    XS,
    Fraction,
    K,
    accepted,
    compile_error,
    has_type,
    pytest,
    range_is,
    rule,
    value,
)

POINTS = "{[0 1] [2 0] [2 5] [-1 3]}"


@rule("min-and-max")
class TestMinAndMax:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(min 3 1 2)", 1),
            ("(max 3 1 2)", 3),
            ("(min 2.5)", 2.5),
            ("(min {3 1} 2)", 1),
            ("(max 1 {2 3} {0})", 3),
            ("(max {1 2})", 2),
            ("(min -1/2 1/3)", Fraction(-1, 2)),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(real|none v {expr})", "v") == expected

    @examples(100)
    @given(st.lists(st.integers(-100, 100), min_size=1, max_size=4), st.integers(-100, 100))
    def test_a_list_counts_as_its_items(self, xs, x):
        items = "{" + " ".join(map(str, xs)) + "}"
        assert value(f"(real v (min {items} {x}))", "v") == min(*xs, x)
        assert value(f"(real v (max {x} {items}))", "v") == max(*xs, x)

    def test_no_items_at_all_give_none(self):
        # With lists known when compiling, it is an error (Rule none-for-known-arguments).
        assert live("(list[real] xs) (real|none v (min xs))")["v"] is None
        assert live("(list[int] xs) (int|none v (max xs xs))")["v"] is None

    def test_min_and_max_take_one_item_or_more(self):
        compile_error("(real v (min))")
        compile_error("(real v (max))")

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (min 1i 2))",
            "(real v (max {1i}))",
            "(real v (min 'a' 'b'))",
            "(real v (max [0 0] [1 1]))",
        ],
    )
    def test_the_items_are_ints_ratios_or_reals(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "decls, expr, t",
        [
            ("(int n 2)", "(min n 3)", "int"),
            ("(int n 2)", "(max n {3 4})", "int"),
            ("", "(min 1 2)", "int"),
            ("(ratio q 1/2)", "(max q 1/3)", "ratio"),
        ],
    )
    def test_the_type_is_the_number_type_of_the_items(self, decls, expr, t):
        has_type(decls, expr, t)

    def test_the_type_has_no_none_when_an_item_is_a_number(self):
        has_type(K, "(min k 2)", "real")
        has_type(K, f"(max {XS})", "real")

    def test_the_type_includes_none_otherwise(self):
        decls = "(list[real] ys {1 2})"
        compile_error(f"{decls} (real v (min ys))")
        accepted(f"{decls} (real|none v (min ys))")

    @pytest.mark.parametrize(
        "decls, expr, lo, hi",
        [
            (K, "(min k 2)", 1, 2),
            (K, "(max k 2)", 2, 3),
            (K, "(min {k 5} 2)", 1, 2),
            (K, "(max {k 0} 2)", 2, 3),
            (f"{K} (real j 0 (>= -1) (<= 4))", "(min k j)", -1, 3),
            (f"{K} (real j 0 (>= -1) (<= 4))", "(max k j)", 1, 4),
        ],
    )
    def test_their_range(self, decls, expr, lo, hi):
        range_is(decls, expr, lo, hi)


@rule("min-and-max")
class TestWithAKey:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            (f"(min {POINTS} (key (fn p p.x)))", (-1, 3)),
            (f"(max {POINTS} (key (fn p p.x)))", (2, 0)),
            (f"(min {POINTS} (key (fn p (dist p [2 4]))))", (2, 5)),
            (f"(max {POINTS} (key (fn p (- p.y))))", (2, 0)),
        ],
    )
    def test_the_first_item_with_the_smallest_or_the_largest_key(self, expr, expected):
        assert value(f"(point|none v {expr})", "v") == expected

    def test_an_empty_list_gives_none(self):
        src = "(list[point] ps) (point|none v (min ps (key (fn p p.x))))"
        assert live(src)["v"] is None

    def test_the_type_is_the_item_type(self):
        has_type(K, "(min {[k 0] [0 1]} (key (fn p p.x)))", "point")
        has_type(K, f"(max {XS} (key (fn x (- x))))", "real")

    def test_the_range_is_the_range_of_the_items(self):
        range_is(K, f"(max {XS} (key (fn x (- x))))", 1, 3)


@rule("min-and-max")
class TestMinAndMaxOfComplexNumbers:
    @pytest.mark.parametrize("f", ["min", "max"])
    def test_a_complex_number_has_no_order(self, f):
        compile_error(f"(complex|none v ({f} 1+2i 3))")
