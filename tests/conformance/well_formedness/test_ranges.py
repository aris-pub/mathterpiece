"""Conformance tests of the rule ranges (docs/spec/well-formedness.md)."""

from ._shared import (
    INT_LIMIT_END,
    Fraction,
    accepted,
    compile_error,
    example,
    examples,
    expr_range_is,
    given,
    math,
    probe,
    rule,
    st,
)

REALS = st.floats(-1e100, 1e100)


@rule("ranges")
class TestRangesOfTypes:
    @examples(50)
    @example(0.0)
    @example(-0.0)
    @example(1.0)
    @given(REALS)
    def test_a_real_above_c_starts_at_the_next_binary64_number(self, c):
        k = f"(real k 1e120 (> {c!r}))"
        expr_range_is(k, "k", math.nextafter(c, math.inf), 1e150)

    @examples(50)
    @example(0.0)
    @given(REALS)
    def test_a_real_below_c_ends_at_the_binary64_number_before(self, c):
        k = f"(real k -1e120 (< {c!r}))"
        expr_range_is(k, "k", -1e150, math.nextafter(c, -math.inf))

    @examples(30)
    @given(st.integers(-(10**6), 10**6), st.integers(0, 10**6))
    def test_an_int_above_or_below_c_ends_at_the_next_int(self, c, width):
        k = f"(int k {c + 1} (> {c}) (< {c + width + 2}))"
        expr_range_is(k, "k", c + 1, c + width + 1, "int")

    def test_a_real_above_0_is_never_0(self):
        accepted("(real k 1 (> 0)) (real v (/ 1 k))")

    def test_an_int_above_0_starts_at_1(self):
        accepted("(int n 1 (> 0)) (real v (/ 1 n))")

    def test_an_int_above_0_ends_at_the_number_limit(self):
        expr_range_is("(int n 1 (> 0))", "n", 1, INT_LIMIT_END, "int")

    # The binary64 number 1e150 lies below 10^150, so it is not the end of the range of an int.
    def test_the_range_of_an_int_ends_past_the_binary64_number_nearest_the_limit(self):
        compile_error(probe("int", "(<= 1e150)") + "(int n 1 (> 0)) (int|none v (probe n))")

    def test_a_ratio_above_c_starts_at_c(self):
        compile_error("(ratio q 1 (> 0)) (ratio v (/ 1 q))")
        accepted("(ratio q 1 (> 0)) (ratio|none v (/ 1 q))")
        accepted("(ratio q 1 (>= 1/2)) (ratio v (/ 1 q))")

    @examples(30)
    @given(
        st.fractions(-10, 10, max_denominator=20),
        st.fractions(0, 10, max_denominator=20).filter(lambda w: w > 0),
    )
    def test_a_ratio_between_two_bounds_that_it_does_not_reach(self, lo, width):
        hi = lo + width
        q = f"(ratio q {_ratio((lo + hi) / 2)} (> {_ratio(lo)}) (< {_ratio(hi)}))"
        # A read of q alone meets (> lo) and (< hi) because its type is a subtype (Rule
        # constraint-proof), so the range is measured on (+ q 0), whose type has no conditions.
        expr_range_is(q, "(+ q 0)", Fraction(lo), Fraction(hi), "ratio")


def _ratio(x: Fraction) -> str:
    return f"{x.numerator}/{x.denominator}"
