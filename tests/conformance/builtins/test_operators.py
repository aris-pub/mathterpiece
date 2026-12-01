"""Conformance tests of the rule operators (docs/spec/builtins.md)."""

import math

from hypothesis import given
from hypothesis import strategies as st

from ..support import examples
from ._shared import Fraction, K, accepted, compile_error, has_type, pytest, rule, value, xfail

INTS = st.integers(-(10**6), 10**6)
NONZERO = INTS.filter(lambda n: n != 0)


@rule("operators")
class TestOperators:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(+ 1 2 3)", 6),
            ("(+ 5)", 5),
            ("(* 2 3 4)", 24),
            ("(* 5)", 5),
            ("(- 5)", -5),
            ("(- 10 1 2)", 7),
            ("(/ 1 2)", Fraction(1, 2)),
            ("(^ 2 10)", 1024),
            ("(mod -1 360)", 359),
            ("(mod 7 -2)", -1),
            ("(mod 7/2 1)", Fraction(1, 2)),
            ("(mod -7.5 2)", 0.5),
        ],
    )
    def test_the_value_of_an_arithmetic_call(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(< 1 2)", True),
            ("(< 2 2)", False),
            ("(<= 2 2)", True),
            ("(> 1/2 0.4)", True),
            ("(>= 1 2)", False),
            ("(not true)", False),
            ("(not false)", True),
        ],
    )
    def test_the_value_of_a_comparison_and_of_not(self, expr, expected):
        assert value(f"(bool v {expr})", "v") is expected

    @examples(200)
    @given(INTS, NONZERO)
    def test_mod_has_the_sign_of_its_divisor(self, a, b):
        assert value(f"(int v (mod {a} {b}))", "v") == a - b * math.floor(Fraction(a, b))

    @examples(100)
    @given(INTS, NONZERO, st.integers(1, 50))
    def test_mod_of_ratios(self, a, b, d):
        x, y = Fraction(a, d), Fraction(b, d)
        expected = x - y * math.floor(x / y)
        assert value(f"(ratio v (mod {a}/{d} {b}/{d}))", "v") == expected

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (+))",
            "(real v (*))",
            "(real v (-))",
            "(real v (/ 1))",
            "(real v (/ 1 2 3))",
            "(real v (^ 2))",
            "(real v (^ 2 3 4))",
            "(bool v (< 1 2 3))",
            "(bool v (<= 1))",
            "(bool v (not true false))",
            "(bool v (not 1))",
            "(bool v (< 1i 2))",
            "(bool v (< 'a' 'b'))",
            "(real v (+ 1 'a'))",
        ],
    )
    def test_the_arguments_that_an_operator_takes(self, src):
        compile_error(src)

    @xfail("mtp-08wd.28", "mod of a complex raises TypeError")
    def test_mod_takes_no_complex(self):
        compile_error("(complex v (mod 1i 2))")

    @pytest.mark.parametrize(
        "expr", ["(< k 2)", "(<= k 2)", "(> k 2)", "(>= k 2)", "(not (< k 2))"]
    )
    def test_a_comparison_and_not_evaluate_to_a_bool(self, expr):
        has_type(K, expr, "bool")
        compile_error(f"{K} (real v {expr})")

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(+ {1 2} {10 20})", [11, 22]),
            ("(- {1 2} {10 20})", [-9, -18]),
            ("(* {1 2} {3 4})", [3, 8]),
            ("(+ {1 2} {10 20} {100 200})", [111, 222]),
        ],
    )
    def test_lists_of_the_same_known_length_item_by_item(self, expr, expected):
        assert value(f"(list[real] v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(* 2 {1 2})", [2, 4]),
            ("(* {1 2} 2)", [2, 4]),
            ("(* 2 0.5 {1 2})", [1.0, 2.0]),
        ],
    )
    def test_reals_times_a_list(self, expr, expected):
        assert value(f"(list[real] v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] v (+ {1 2} {10 20 30}))",
            "(list[real] xs {1 2}) (list[real] v (+ xs xs))",
            "(list[real] v (+ 2 {1 2}))",
            "(list[real] v (- {1 2} 1))",
            "(list[real] v (/ {1 2} 2))",
            "(list[real] v (* {'a'} 2))",
            pytest.param(
                "(list[real] v (* {1 2} {3 4} 2))",
                marks=xfail("mtp-08wd.28", "* of two lists and a real is accepted"),
            ),
        ],
    )
    def test_other_calls_on_lists_are_compile_errors(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(+ [1 2] [3 4])", (4, 6)),
            ("(- [1 2] [3 5])", (-2, -3)),
            ("(* [1 2] 2)", (2, 4)),
            ("(* 2 [1 2])", (2, 4)),
            pytest.param(
                "(/ [2 4] 2)",
                (1, 2),
                marks=xfail("mtp-08wd.28", "/ takes no point"),
            ),
        ],
    )
    def test_points(self, expr, expected):
        assert value(f"(point v {expr})", "v") == expected

    def test_equality_takes_two_values(self):
        assert value("(bool v (= {1 2} {1 2}))", "v") is True
        assert value("(bool v (!= 1 2))", "v") is True
        compile_error("(bool v (= 1 1 1))")

    def test_an_arithmetic_call_is_not_a_bool(self):
        compile_error(f"{K} (bool v (+ k 1))")
        accepted(f"{K} (real v (+ k 1))")
