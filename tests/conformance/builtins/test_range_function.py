"""Conformance tests of the rule range-function (docs/spec/builtins.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    RANGE,
    Fraction,
    accepted,
    compile_error,
    pytest,
    range_is,
    rule,
    value,
    xfail,
)

N = "(int n 3 (>= 2) (<= 5))"


@rule("range-function")
class TestRangeFunction:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            pytest.param("(range 0 5)", [0, 1, 2, 3, 4], marks=RANGE),
            pytest.param("(range 3 3)", [], marks=RANGE),
            ("(range 0 5 (gap 1))", [0, 1, 2, 3, 4]),
            ("(range 5 0 (gap -2))", [5, 3, 1]),
            ("(range 0 -3 (gap -1))", [0, -1, -2]),
            ("(range 0 3 (gap -1))", []),
            ("(range 0 1 (gap 0.25))", [0.0, 0.25, 0.5, 0.75]),
            ("(range 0 0.3 (gap 0.1))", [0.0, 0.1, 0.2]),
            ("(range 0 1 (num 5))", [0, 0.25, 0.5, 0.75, 1]),
            ("(range 1 0 (num 3))", [1, 0.5, 0]),
            ("(range 0 1 (num 1))", [0]),
            ("(range 0 4 (num 3))", [0, 2, 4]),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(list[real] v {expr})", "v") == expected

    @xfail(
        "mtp-ydd4.7.38",
        "range with num rounds twice: (range 1.0 0.0 (num 3)) has the item 0.6666666666666667, and "
        "the exact value 2/3 rounds to 0.6666666666666666",
    )
    @examples(200)
    @example(1.0, 0.0, 3)
    @given(st.floats(-100, 100), st.floats(-100, 100), st.integers(2, 12))
    def test_num_gives_numbers_evenly_apart_each_rounded_once(self, lo, hi, k):
        exact = [Fraction(lo) + i * (Fraction(hi) - Fraction(lo)) / (k - 1) for i in range(k)]
        got = value(f"(list[real] v (range {lo!r} {hi!r} (num {k})))", "v")
        assert got == [float(x) for x in exact]

    @pytest.mark.parametrize(
        "expr",
        [
            "(range 0 4 (gap 2))",
            "(range 0 4 (num 3))",
            "(range 4 0 (gap -1))",
            pytest.param("(range 0 4)", marks=RANGE),
        ],
    )
    def test_a_known_call_whose_items_are_whole_ints_is_a_list_of_ints(self, expr):
        accepted(f"(list[int] v {expr})")

    @pytest.mark.parametrize(
        "expr",
        [
            "(range 0 3 (num 3))",
            "(range 0 4 (gap 2.0))",
            "(range 0.0 4 (gap 2))",
            "(range 0.5 3 (gap 1))",
            "(range 0 1 (gap 0.5))",
        ],
    )
    def test_any_other_known_call_is_a_list_of_reals(self, expr):
        accepted(f"(list[real] v {expr})")
        compile_error(f"(list[int] v {expr})")

    def test_a_call_that_is_not_known_has_its_type_from_its_arguments(self):
        accepted(f"{N} (list[int] v (range 0 n (gap 1)))")
        accepted(f"{N} (list[real] v (range 0 n (num 3)))")
        compile_error(f"{N} (list[int] v (range 0 n (num 3)))")
        compile_error(f"{N} (list[int] v (range 0 n (gap 0.5)))")
        compile_error("(real k 1) (list[int] v (range 0 k (gap 1)))")

    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] v (range 0 1i (gap 1)))",
            "(list[real] v (range 0 'a' (gap 1)))",
            "(list[real] v (range 0 1 (num 2.5)))",
            "(list[real] v (range 0 (gap 1)))",
        ],
    )
    def test_the_arguments_are_numbers(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "expr, lo, hi",
        [
            ("(range 1 n (gap 1))", 1, 5),
            ("(range n 1 (gap -1))", 1, 5),
            ("(range 1 n (num 4))", 1, 5),
            ("(range 3 n (gap 1))", 2, 5),
        ],
    )
    def test_the_range_of_the_items(self, expr, lo, hi):
        t = "int" if "gap" in expr else "real"
        range_is(N, f"(. {expr} 0)", lo, hi, t)
