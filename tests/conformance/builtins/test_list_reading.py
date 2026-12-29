"""Conformance tests of the rule list-reading (docs/spec/builtins.md)."""

from ..live import live
from ._shared import (
    XS,
    Fraction,
    K,
    compile_error,
    has_type,
    kind,
    pytest,
    range_is,
    rule,
    value,
)


@rule("list-reading")
class TestSum:
    @pytest.mark.parametrize(
        "expr, expected, t",
        [
            ("(sum {1 2 3})", 6, "int"),
            ("(sum (as list[int] {}))", 0, "int"),
            ("(sum {1/2 1/3})", Fraction(5, 6), "ratio"),
            ("(sum {1 0.5})", 1.5, "real"),
            ("(sum {1i 2})", 2 + 1j, "complex"),
        ],
    )
    def test_its_value_and_its_type(self, expr, expected, t):
        assert value(f"({t} v {expr})", "v") == expected
        assert kind(expr) == t

    def test_its_range_is_the_range_of_its_type(self):
        range_is(K, f"(sum {XS})", None, None)

    def test_the_items_are_numbers(self):
        compile_error("(real v (sum {'a' 'b'}))")
        compile_error("(real v (sum {true}))")


@rule("list-reading")
class TestHasAndIndex:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(has? {1 2 3} 2)", True),
            ("(has? {1 2 3} 4)", False),
            ("(has? {{1 2} {3}} {1 2})", True),
            ("(has? {'a' 'b'} 'b')", True),
            ("(has? (as list[int] {}) 1)", False),
        ],
    )
    def test_has(self, expr, expected):
        assert value(f"(bool v {expr})", "v") is expected

    def test_has_is_a_bool(self):
        has_type(K, f"(has? {XS} 2)", "bool")

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(index {5 6 7} 7)", 2),
            ("(index {5 6 5} 5)", 0),
            ("(index {{1 2} {3}} {3})", 1),
        ],
    )
    def test_index(self, expr, expected):
        assert value(f"(int|none v {expr})", "v") == expected

    def test_index_of_what_is_not_there(self):
        assert live("(list[int] xs {5 6 7}) (int|none v (index xs 9))")["v"] is None

    def test_the_type_of_index_includes_none(self):
        has_type(K, f"(index {XS} 2)", "int|none")
        compile_error(f"{K} (int v (index {XS} 2))")

    def test_the_range_of_index(self):
        range_is(K, f"(index {XS} 2)", 0, 2, "int")
        range_is(f"{K} (list[real] ys {{1 2}})", "(index ys k)", 0, None, "int")
