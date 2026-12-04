"""Conformance tests of the rule constraint-proof (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    examples,
    given,
    probe,
    pytest,
    rule,
    st,
)

OPS = {
    ">=": lambda lo, hi, c: lo >= c,
    ">": lambda lo, hi, c: lo > c,
    "<=": lambda lo, hi, c: hi <= c,
    "<": lambda lo, hi, c: hi < c,
}

SIDE = "(type side string (one-of 'l' 'r')) (func f ((side x)) x) "

PAIR = "(func f (((list[real] (length 2)) x)) 1) "


def meets(src: str, ok: bool) -> None:
    (accepted if ok else compile_error)(src)


@rule("constraint-proof")
class TestAKnownValue:
    @examples(40)
    @given(st.sampled_from(sorted(OPS)), st.integers(-5, 5), st.integers(-5, 5))
    def test_a_known_number_meets_a_comparison(self, op, x, c):
        meets(probe("real", f"({op} {c})") + f"(real v (probe {x}))", OPS[op](x, x, c))

    def test_a_known_number_by_name(self):
        accepted(probe("real", "(>= 0)") + "(real a const@2) (real v (probe a))")
        compile_error(probe("real", "(>= 0)") + "(real a const@-2) (real v (probe a))")

    def test_a_known_string_meets_a_choice(self):
        accepted(SIDE + "(string v (f 'l'))")
        compile_error(SIDE + "(string v (f 'x'))")

    def test_a_known_list_meets_a_length(self):
        accepted(PAIR + "(real v (f {1 2}))")
        compile_error(PAIR + "(real v (f {1 2 3}))")


@rule("constraint-proof")
class TestASubtype:
    def test_a_value_of_a_choice_type(self):
        accepted(SIDE + "(side s 'l') (string v (f s))")

    def test_a_free_string(self):
        compile_error(SIDE + "(string s 'l') (string v (f s))")

    def test_a_list_of_a_type_with_a_length(self):
        accepted(PAIR + "((list[real] (length 2)) xs {1 2}) (real v (f xs))")

    def test_a_free_list(self):
        compile_error(PAIR + "(list[real] xs {1 2}) (real v (f xs))")

    def test_a_number_whose_type_has_the_condition(self):
        accepted(probe("real", "(>= 0)") + "((real (>= 0)) a 1) (real v (probe a))")

    @pytest.mark.parametrize(
        "t, decl",
        [
            ("real", "(ratio a 1/2 (> 0))"),
            ("real", "(real a 0.5 (> 0))"),
            ("real", "(int a 1 (> 0))"),
            ("real", "(int a 1 (>= 1))"),
            ("ratio", "(ratio a 1/2 (> 0))"),
            ("ratio", "(int a 1 (> 0))"),
        ],
    )
    def test_a_number_whose_type_is_above_0(self, t, decl):
        accepted(probe(t, "(> 0)") + decl + " (real v (probe a))")

    @pytest.mark.parametrize(
        "t, decl",
        [
            ("real", "(ratio a -1/2 (< 0))"),
            ("real", "(real a -0.5 (< 0))"),
            ("real", "(int a -1 (< 0))"),
            ("ratio", "(ratio a -1/2 (< 0))"),
            ("ratio", "(int a -1 (< 0))"),
        ],
    )
    def test_a_number_whose_type_is_below_0(self, t, decl):
        accepted(probe(t, "(< 0)") + decl + " (real v (probe a))")

    def test_each_condition_on_its_own(self):
        # (> 0) is met because the type of a is a subtype, and (<= 2) because the range of a lies
        # inside it.
        accepted(probe("real", "(> 0) (<= 2)") + "(ratio a 1/2 (> 0) (<= 1)) (real v (probe a))")
        compile_error(
            probe("real", "(> 0) (< 1)") + "(ratio a 1/2 (> 0) (<= 1)) (real v (probe a))"
        )
        compile_error(probe("real", "(> 0)") + "(ratio a 1/2 (>= 0)) (real v (probe a))")


@rule("constraint-proof")
class TestARange:
    def test_a_sum_whose_range_lies_inside(self):
        k = "(real k 2 (>= 1) (<= 5)) "
        accepted(probe("real", "(> 0)") + k + "(real v (probe (+ k 1)))")
        accepted(probe("real", "(>= 2)") + k + "(real v (probe (+ k 1)))")
        compile_error(probe("real", "(> 2)") + k + "(real v (probe (+ k 1)))")
        accepted(probe("real", "(<= 6)") + k + "(real v (probe (+ k 1)))")
        compile_error(probe("real", "(< 6)") + k + "(real v (probe (+ k 1)))")

    @examples(60)
    @given(
        st.sampled_from(sorted(OPS)),
        st.integers(-6, 6),
        st.integers(0, 6),
        st.integers(-6, 6),
        st.integers(-8, 8),
    )
    def test_a_comparison_is_met_when_the_range_lies_inside_it(self, op, lo, w, shift, c):
        hi = lo + w
        src = probe("real", f"({op} {c})") + f"(real k {lo} (>= {lo}) (<= {hi}))"
        meets(src + f" (real v (probe (+ k {shift})))", OPS[op](lo + shift, hi + shift, c))

    @pytest.mark.parametrize("t", ["int", "ratio"])
    def test_a_range_of_ints_and_ratios(self, t):
        k = f"({t} k 2 (>= 1) (<= 5)) "
        accepted(probe(t, "(>= 2)") + k + f"({t} v (probe (+ k 1)))")
        compile_error(probe(t, "(> 2)") + k + f"({t} v (probe (+ k 1)))")

    @pytest.mark.parametrize("t", ["int", "ratio"])
    def test_an_int_or_a_ratio_with_one_bound_where_a_real_is_expected(self, t):
        k = f"({t} k 1 (>= 1)) ({t} j -1 (<= -1)) "
        accepted(k + "(scene s (circle c (r k)))")
        accepted(k + "(real v (+ k 1) (>= 0))")
        accepted(probe("real", "(>= 0)") + k + "(real v (probe k))")
        accepted(probe("real", "(< 0)") + k + "(real v (probe j))")
        compile_error(probe("real", "(>= 2)") + k + "(real v (probe k))")
        compile_error(probe("real", "(< 0)") + k + "(real v (probe k))")
        compile_error(probe("real", "(< -1)") + k + "(real v (probe j))")
