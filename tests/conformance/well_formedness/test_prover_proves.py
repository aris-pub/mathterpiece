"""Conformance tests of the rule prover-proves (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    examples,
    expr_range_is,
    given,
    int_var,
    probe,
    pytest,
    real_var,
    rule,
    st,
)


@rule("prover-proves")
class TestWhatTheProverProves:
    def test_a_value_accepted_where_it_is_written(self):
        accepted("(real k 1 (>= 0) (<= 2)) (scene s (circle c (r (* 2 k))))")
        compile_error("(scene s (circle c (r 'one')))")
        compile_error("(real k 1) (scene s (circle c (r k)))")

    def test_a_value_that_may_be_none_where_none_is_not_allowed(self):
        compile_error("(real k 1) (real v (/ 1 k))")
        accepted("(real k 1) (real|none v (/ 1 k))")

    @pytest.mark.parametrize("src", ["(real v (sqrt -1))", "(real|none v (sqrt -1))"])
    def test_an_expression_whose_arguments_are_known_and_that_evaluates_to_none(self, src):
        compile_error(src)

    def test_the_length_of_a_foreach_known_while_drawing_is_bounded(self):
        accepted("(int n 3 (>= 0) (<= 10)) (scene s (foreach i n (circle_ (r 1))))")
        compile_error("(int n 3) (scene s (foreach i n (circle_ (r 1))))")

    def test_a_clause_that_the_form_around_it_does_not_take(self):
        compile_error("(scene s (circle c (r 1) (width 2)))")

    def test_a_source_that_breaks_a_rule_of_well_formedness(self):
        compile_error("(real a 0) (real k (* 2 a)) (button b (move k (to 1) (duration 0)))")

    @pytest.mark.parametrize("q", ["(real q 0.5 (> 0))", "(int q 1 (> 0))", "(ratio q 1/2 (> 0))"])
    def test_a_step_whose_type_is_above_0(self, q):
        accepted(q + " (real k 0.5) (slider s k (from 0) (to 1) (step q) (ticks q))")
        accepted(q + " (real k 0.5) (number-field s k (step q))")


@rule("prover-proves")
class TestNothingElse:
    @examples(30)
    @given(st.integers(-5, 5), st.integers(0, 5))
    def test_two_reads_of_one_variable_are_two_values(self, lo, width):
        hi = lo + width
        k = real_var("k", lo, hi)
        products = [lo * lo, lo * hi, hi * hi]
        expr_range_is(k, "(- k k)", -width, width)
        expr_range_is(k, "(* k k)", min(products), max(products))

    def test_a_difference_that_is_always_zero_may_be_none_as_a_divisor(self):
        compile_error("(real k 1 (>= 1) (<= 2)) (real v (/ 1 (- k k)))")
        accepted("(real k 1 (>= 1) (<= 2)) (real|none v (/ 1 (- k k)))")

    def test_a_square_is_not_known_to_be_at_least_0(self):
        compile_error(
            probe("real", "(>= 0)") + "(real k 1 (>= -1) (<= 1)) (real|none v (probe (* k k)))"
        )

    def test_the_prover_never_searches_for_a_value(self):
        # The range of (- n 0.5) holds 0, though no int n makes it 0.
        compile_error(int_var("n", 0, 3) + " (real v (/ 1 (- n 0.5)))")
