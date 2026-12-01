"""Conformance tests of the rule string-functions (docs/spec/builtins.md)."""

from decimal import ROUND_HALF_UP, Decimal

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import FMT, K, accepted, compile_error, has_type, pytest, rule, value, xfail

REALS = st.floats(-1e150, 1e150)


def fmt(expr: str) -> str:
    return value(f"(string v (fmt {expr}))", "v")


@rule("string-functions")
class TestConcat:
    def test_its_value(self):
        assert value("(string v (concat 'a' 'b' 'c'))", "v") == "abc"
        assert value("(string v (concat 'a'))", "v") == "a"
        assert value("(string v (concat '' 'x' ''))", "v") == "x"

    @xfail("mtp-08wd.28", "(concat) with no parts is the empty string")
    def test_concat_takes_one_string_or_more(self):
        compile_error("(string v (concat))")

    def test_the_parts_are_strings(self):
        compile_error("(string v (concat 'a' 1))")
        compile_error("(string v (concat 'a' #'red'))")

    def test_it_evaluates_to_a_string(self):
        has_type("(string s 'a')", "(concat s 'b')", "string")
        compile_error("(string s 'a') (real v (concat s 'b'))")


@rule("string-functions")
class TestFmt:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("3", "3"),
            ("-12", "-12"),
            ("0.1", "0.1"),
            ("1.0", "1.0"),
            ("1e22", "1e+22"),
            ("-2.5", "-2.5"),
            ("'hi'", "hi"),
            ("''", ""),
        ],
    )
    def test_ints_reals_and_strings(self, expr, expected):
        assert fmt(expr) == expected

    @FMT
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("1/3", "1/3"),
            ("-2/4", "-1/2"),
            ("1+2i", "1.0+2.0i"),
            ("1-2i", "1.0-2.0i"),
            ("0.5+0i", "0.5+0.0i"),
            ("true", "true"),
            ("false", "false"),
            ("[1 2.5]", "[1.0 2.5]"),
            ("{1 2}", "{1 2}"),
            ("{{1 2} {3}}", "{{1 2} {3}}"),
            ("{[1 2] [3 4]}", "{[1.0 2.0] [3.0 4.0]}"),
            ("{'a' 'b'}", "{a b}"),
            ("{1/2 1/3}", "{1/2 1/3}"),
        ],
    )
    def test_ratios_complexes_bools_points_and_lists(self, expr, expected):
        assert fmt(expr) == expected

    @examples(300)
    @example(0.1)
    @example(1e-7)
    @example(1e16)
    @given(REALS)
    def test_a_real_is_the_shortest_decimal(self, x):
        assert fmt(repr(x)) == repr(x)

    @examples(100)
    @given(st.integers(-(10**30), 10**30))
    def test_an_int_in_decimal_digits(self, n):
        assert fmt(str(n)) == str(n)

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("2.675 '.2f'", "2.68"),
            ("0.125 '.2f'", "0.13"),
            ("-0.125 '.2f'", "-0.13"),
            ("1/3 '.2f'", "0.33"),
            ("'ab' '>4'", "  ab"),
            ("1234567 ','", "1,234,567"),
            ("3 '05d'", "00003"),
            ("0.5 '.0%'", "50%"),
        ],
    )
    def test_a_format_spec(self, expr, expected):
        assert fmt(expr) == expected

    def test_a_ratio_is_rounded_exactly(self):
        assert fmt("1/8 '.2f'") == "0.13"

    @xfail(
        "mtp-08wd.28",
        "with more places than the shortest decimal has, fmt writes the digits of the binary "
        "value: (fmt 536870912.0429688 '.8f') is '536870912.04296875', not '536870912.04296880'",
    )
    @examples(300)
    @example(536870912.0429688, 8)
    @given(st.floats(-1e9, 1e9), st.integers(0, 8))
    def test_a_format_spec_rounds_halves_away_from_0(self, x, d):
        exact = Decimal(repr(x)).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
        assert fmt(f"{x!r} '.{d}f'") == f"{exact:.{d}f}"

    @pytest.mark.parametrize(
        "src",
        [
            "(string v (fmt true '>5'))",
            "(string v (fmt [1 2] '.2f'))",
            "(string v (fmt {1 2} '.2f'))",
            pytest.param(
                "(string v (fmt #'red'))",
                marks=xfail("mtp-08wd.28", "fmt takes a color"),
            ),
            "(string v (fmt (fn x x)))",
            "(string v (fmt 1 2))",
        ],
    )
    def test_the_values_that_fmt_takes(self, src):
        compile_error(src)

    def test_it_evaluates_to_a_string(self):
        has_type(K, "(fmt k)", "string")
        has_type(K, "(fmt k '.2f')", "string")
        accepted(f"{K} (string v (fmt {{k k}}))")
        compile_error(f"{K} (real v (fmt k))")

    def test_an_interpolated_string(self):
        src = "(string v (let ((x 1/3)) f'x = {x:.2f}!'))"
        assert value(src, "v") == "x = 0.33!"
