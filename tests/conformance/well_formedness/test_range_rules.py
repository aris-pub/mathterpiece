"""Conformance tests of the rule range-rules (docs/spec/well-formedness.md)."""

from ._shared import (
    Fraction,
    accepted,
    compile_error,
    examples,
    expr_range_is,
    given,
    int_var,
    pytest,
    range_is,
    real_var,
    rule,
    st,
)


@rule("range-rules")
class TestRangesAreClamped:
    @pytest.mark.parametrize(
        "src",
        [
            "(real k 1) (real v (* k k) (<= 1e150))",
            "(real k 1) (real v (* k k k) (>= -1e150))",
            "(real k 1) (real v (^ 2 k) (<= 1e150))",
            "(real k 1) (real v (exp k) (<= 1e150))",
            "(real k 2 (> 0)) (real h (/ 1 k) (<= 1e150))",
            "(real k -2 (< 0)) (real h (/ 1 k) (>= -1e150))",
            "(real k 1 (>= 1e-300)) (real h (* (/ 1 k) (/ 1 k)) (<= 1e150))",
        ],
    )
    def test_a_range_never_passes_the_number_limit(self, src):
        accepted(src)

    def test_a_range_past_the_largest_binary64_number_gives_no_none(self):
        accepted("(real k 2 (> 0)) (real h (/ 1 k))")
        accepted("(real a) (real b) (real c) (real d (* a b c))")

    def test_a_pole_still_gives_none(self):
        compile_error("(real k 2 (>= 0)) (real h (/ 1 k))")
        compile_error("(real k 1 (>= 0) (<= 180)) (real h (tand k))")


SMALL = st.integers(-6, 6)
WIDTH = st.integers(0, 6)

K = real_var("k", -3, 2)
KJ = K + " " + real_var("j", 1, 4)


def two(lo1, w1, lo2, w2) -> str:
    return real_var("k", lo1, lo1 + w1) + " " + real_var("j", lo2, lo2 + w2)


@rule("range-rules")
class TestRangesOfReads:
    def test_a_number_known_in_the_prove_step(self):
        expr_range_is(real_var("k", 0, 1), "(+ k 3)", 3, 4)

    def test_a_read_of_a_free_container(self):
        expr_range_is(K, "k", -3, 2)
        expr_range_is("(real k 1)", "k", -1e150, 1e150)
        expr_range_is("(scene s (circle c (r 1)))", "c.r", 0, 1e150)

    def test_a_read_of_a_bound_container(self):
        expr_range_is(K + " (real j (* 2 k))", "j", -6, 4)

    def test_a_read_of_a_bound_container_with_conditions(self):
        expr_range_is(K + " (real|none j (* 2 k) (>= -100) (<= 0))", "j", -6, 0)
        expr_range_is(K + " (real|none j (* 2 k) (<= 0))", "j", -6, 0)
        expr_range_is(K + " (real|none j (* 2 k) (>= -100))", "j", -6, 4)

    def test_a_parameter_in_its_body(self):
        range_is("(func f (((real (>= 0) (<= 2)) x)) (probe x))", 0, 2)

    def test_a_parameter_of_a_function_passed_to_a_built_in_function(self):
        range_is("(list[int] v (map {1 2 3} (fn ((int x)) (probe x))))", 1, 3, "int")

    def test_a_let_name(self):
        expr_range_is(K, "(let ((m (* 2 k))) m)", -6, 4)

    def test_the_name_of_a_foreach_over_a_count(self):
        range_is(
            int_var("n", 1, 5) + " (scene s (foreach i n (circle_ (r (probe i)))))", 0, 4, "int"
        )

    def test_the_name_of_a_foreach_over_a_list(self):
        range_is(real_var("k", 1, 2) + " (scene s (foreach x {k 3} (circle_ (r (probe x)))))", 1, 3)

    def test_an_item_of_a_list(self):
        expr_range_is("(list[(real (>= 0) (<= 1))] xs {0.5 1})", "(. xs 0)", 0, 1)

    def test_a_modular_type(self):
        # A modular type is a subtype only of itself, so the range is read through unwrap
        # (Rule modular-types).
        expr_range_is("((modular int 0 4) m 1)", "(unwrap m)", 0, 4, "int")


@rule("range-rules")
class TestRangesOfOperations:
    @examples(30)
    @given(SMALL, WIDTH)
    def test_minus_one_argument(self, lo, w):
        expr_range_is(real_var("k", lo, lo + w), "(- k)", -(lo + w), -lo)

    @examples(30)
    @given(SMALL, WIDTH, SMALL, WIDTH)
    def test_a_sum(self, lo1, w1, lo2, w2):
        expr_range_is(two(lo1, w1, lo2, w2), "(+ k j 1)", lo1 + lo2 + 1, lo1 + w1 + lo2 + w2 + 1)

    @examples(30)
    @given(SMALL, WIDTH, SMALL, WIDTH)
    def test_a_difference(self, lo1, w1, lo2, w2):
        hi1, hi2 = lo1 + w1, lo2 + w2
        expr_range_is(two(lo1, w1, lo2, w2), "(- k j 1)", lo1 - hi2 - 1, hi1 - lo2 - 1)

    @examples(30)
    @given(SMALL, WIDTH, SMALL, WIDTH)
    def test_a_product(self, lo1, w1, lo2, w2):
        products = [a * b * 2 for a in (lo1, lo1 + w1) for b in (lo2, lo2 + w2)]
        expr_range_is(two(lo1, w1, lo2, w2), "(* k j 2)", min(products), max(products))

    @examples(30)
    @given(SMALL, WIDTH, st.integers(1, 6), WIDTH, st.booleans())
    def test_a_quotient_whose_divisor_never_holds_0(self, lo1, w1, lo2, w2, negative):
        if negative:
            lo2 = -(lo2 + w2)
        quotients = [float(Fraction(a, b)) for a in (lo1, lo1 + w1) for b in (lo2, lo2 + w2)]
        expr_range_is(two(lo1, w1, lo2, w2), "(/ k j)", min(quotients), max(quotients))

    @examples(30)
    @given(SMALL, WIDTH, st.integers(-6, 0), st.integers(0, 6))
    def test_a_quotient_whose_divisor_holds_0(self, lo1, w1, lo2, hi2):
        expr_range_is(two(lo1, w1, lo2, hi2 - lo2), "(/ k j)", -1e150, 1e150)

    @examples(30)
    @given(SMALL, WIDTH, SMALL, WIDTH)
    def test_mod(self, lo1, w1, lo2, w2):
        hi2 = lo2 + w2
        expr_range_is(two(lo1, w1, lo2, w2), "(mod k j)", min(0, lo2), max(0, hi2))

    @examples(30)
    @given(SMALL, WIDTH)
    def test_abs(self, lo, w):
        hi = lo + w
        ends = (
            (0, max(-lo, hi)) if lo <= 0 <= hi else (min(abs(lo), abs(hi)), max(abs(lo), abs(hi)))
        )
        expr_range_is(real_var("k", lo, hi), "(abs k)", *ends)

    @pytest.mark.parametrize(
        "decls, expr, lo, hi",
        [
            (real_var("k", 1, 2) + " " + real_var("j", 1, 3), "(^ k j)", 1, 8),
            (real_var("k", 0, 2) + " " + real_var("j", 1, 3), "(^ k j)", 0, 8),
            (real_var("k", 4, 9) + " " + real_var("j", 0.5, 1), "(^ k j)", 2, 9),
            (K, "(^ k 2)", 0, 9),
            (K, "(^ k 3)", -27, 8),
            (K, "(^ k 0)", 1, 1),
            (real_var("k", 1, 2), "(^ k -1)", 0.5, 1),
            (real_var("k", -4, -2), "(^ k -2)", 0.0625, 0.25),
            (K + " " + real_var("j", 1, 3), "(^ k j)", -1e150, 1e150),
            (K + " " + int_var("n", -1, 2), "(^ k n)", -1e150, 1e150),
        ],
    )
    def test_a_power(self, decls, expr, lo, hi):
        expr_range_is(decls, expr, lo, hi)

    def test_an_if(self):
        expr_range_is(KJ + " (bool b true)", "(if b (* 2 k) j)", -6, 4)

    def test_an_if_whose_condition_is_known(self):
        expr_range_is(KJ, "(if true k j)", -3, 2)
        expr_range_is(KJ, "(if false k j)", 1, 4)

    def test_or_default(self):
        expr_range_is(K + " (real|none j (* 2 k) (<= 0))", "(or? j 3)", -6, 3)


@rule("range-rules")
class TestRangesOfCalls:
    def test_a_call_of_a_function_works_out_its_body_again(self):
        expr_range_is(K + " (func dbl ((real x)) (* 2 x))", "(dbl k)", -6, 4)

    def test_a_call_of_a_function_whose_body_is_clamped(self):
        clamped = "(func clamped ((real x) (real lo) (real hi)) (min hi (max lo x)))"
        expr_range_is("(real k 1) " + clamped, "(clamped k 0 1)", 0, 1)

    def test_a_call_of_a_function_with_a_result_type(self):
        g = "(func[(real (>= -1) (<= 1))] g ((real x)) (sin x))"
        expr_range_is(K + " " + g, "(g k)", -1, 1)
        f = "(func[(real (>= 0) (<= 5))] f ((real x)) (min 5 (abs x)))"
        expr_range_is(K + " " + f, "(f k)", 0, 3)

    def test_a_call_of_a_function_inside_its_own_body(self):
        range_is(
            "(func[(int (>= 0) (<= 9))] f ((int n)) (if (<= n 0) 0 (probe (f (- n 1)))))",
            0,
            9,
            "int",
        )

    def test_a_call_of_a_built_in_function(self):
        expr_range_is(K, "(sin k)", -1, 1)
        expr_range_is(K, "(sign k)", -1, 1)
        expr_range_is(real_var("k", 0, 3), "(floor (* 1.5 k))", 0, 4)


@rule("range-rules")
class TestEndsWorkedOutOnce:
    def test_an_end_of_several_ends_is_clamped_once(self):
        big = "(real k 1e150 (>= 1e150)) (real j -1e150 (<= -1e150))"
        expr_range_is(big, "(+ k k j)", 1e150, 1e150)
        expr_range_is(big, "(- k j j)", 1e150, 1e150)
        expr_range_is("(real k 1e150 (>= 1e150))", "(* k k 1e-150)", 1e150, 1e150)


@rule("range-rules")
class TestModOfTwoInts:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.143: the range is from 0 to 10")
    def test_the_upper_end_is_one_below_the_divisor(self):
        accepted("(int n 3) (func f (((int (<= 9)) x)) x) (int u (f (mod n 10)))")
