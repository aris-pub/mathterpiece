"""Conformance tests of the rule may-evaluate-to-none (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    examples,
    given,
    pytest,
    real_var,
    rule,
    st,
    value,
)

SMALL = st.integers(-6, 6)
WIDTH = st.integers(0, 6)


def none_iff(decls: str, expr: str, may_be_none: bool) -> None:
    """The type of expr includes none exactly when may_be_none."""
    accepted(f"{decls} (real|none v {expr})")
    if may_be_none:
        compile_error(f"{decls} (real v {expr})")
    else:
        accepted(f"{decls} (real v {expr})")


@rule("may-evaluate-to-none")
class TestMayEvaluateToNone:
    def test_a_quotient_by_a_free_real(self):
        none_iff("(real k 1)", "(/ 1 k)", True)
        none_iff("(real k 1 (>= 1))", "(/ 1 k)", False)

    @examples(40)
    @given(SMALL, WIDTH)
    def test_a_quotient_includes_none_when_the_range_of_the_divisor_holds_0(self, lo, w):
        none_iff(real_var("k", lo, lo + w), "(/ 1 k)", lo <= 0 <= lo + w)

    @examples(40)
    @given(SMALL, WIDTH)
    def test_a_square_root_includes_none_when_the_range_holds_a_value_below_0(self, lo, w):
        none_iff(real_var("k", lo, lo + w), "(sqrt k)", lo < 0)

    @examples(40)
    @given(SMALL, WIDTH)
    def test_a_logarithm_includes_none_when_the_range_holds_0_or_less(self, lo, w):
        none_iff(real_var("k", lo, lo + w), "(log k)", lo <= 0)

    @pytest.mark.parametrize(
        "decls, expr, may_be_none",
        [
            (real_var("k", 0, 1) + " " + real_var("j", 1, 2), "(/ k j)", False),
            (real_var("k", 1, 2) + " " + real_var("j", 0, 1), "(/ k j)", True),
            (real_var("k", 1, 2) + " " + real_var("j", 1, 2), "(/ k (- j k))", True),
            (real_var("k", -1, 1), "(asin k)", False),
            (real_var("k", -1, 2), "(asin k)", True),
            (real_var("k", 0, 80), "(tand k)", False),
            (real_var("k", 0, 90), "(tand k)", True),
        ],
    )
    def test_the_range_of_each_argument(self, decls, expr, may_be_none):
        none_iff(decls, expr, may_be_none)

    def test_an_expression_that_is_folded(self):
        assert value("(real v (/ 1 2))", "v") == 0.5
        assert value("(real k 2 (const)) (real v (/ 1 k))", "v") == 0.5

    def test_a_circle_whose_radius_is_the_inverse_of_a_variable_at_least_1(self):
        accepted(
            "(real k 2 (>= 1) (<= 5)) (scene s (circle c (r (/ 1 k)) (fill #'teal')))"
            " (canvas v (x -1.2) (y -1.2) (width 2.4) (height 2.4) s)"
        )
