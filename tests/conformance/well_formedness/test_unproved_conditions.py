"""Conformance tests of the rule unproved-conditions (docs/spec/well-formedness.md)."""

from ._shared import (
    CHOREO_ARGUMENT,
    LIST_ITEM_CONDITION,
    accepted,
    compile_error,
    has_check,
    mtpc,
    obj,
    pytest,
    rule,
    value,
)

H = "(func[(real|none (>= 0))] h ((real x)) x) "


@rule("unproved-conditions")
class TestUnprovedConditions:
    @pytest.mark.parametrize(
        "src", ["(real k 5 (<= 3))", "(scene s (circle c (r (- 1 2))))", "(int n 2 (one-of 1 3))"]
    )
    def test_a_value_known_in_the_prove_step(self, src):
        compile_error(src)

    def test_the_value_of_a_bound_variable(self):
        src = "(real k 1 (>= 0) (<= 2)) (real|none v (* 2 k) (<= 3))"
        assert has_check(src, "v")

    def test_the_value_of_a_bound_variable_that_is_proved(self):
        assert not has_check("(real k 1 (>= 0) (<= 1)) (real|none v (* 2 k) (<= 3))", "v")

    def test_the_value_of_a_bound_attribute(self):
        d = mtpc("(real k 1) (scene s (circle|none c (r (* 2 k))))")
        assert obj(d, "c")["attrs"]["r"]["bound"][0] == "check"

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (func g (((real (>= 0)) x)) (* 2 x)) (real v (g a))",
            "(real a 1) (motif m ((real w 1 (>= 0))) (circle c (r w))) (scene s (m p (w a)))",
        ],
    )
    def test_an_argument_of_a_call_and_of_a_motif(self, src):
        compile_error(src)

    @CHOREO_ARGUMENT
    def test_an_argument_of_an_animation(self):
        compile_error(
            "(real a 1) (real k 0) (choreo an (((real (>= 0)) w)) (move k (to w) (duration 0)))"
            " (button b (animation (an a)))"
        )

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (func g (((real (>= 0)) x)) (* 2 x)) (real v (g (abs a)))",
            "(real a 1) (motif m ((real w 1 (>= 0))) (circle c (r w))) (scene s (m p (w (abs a))))",
        ],
    )
    def test_an_argument_that_is_proved(self, src):
        accepted(src)

    def test_the_body_of_a_function_whose_result_type_includes_none(self):
        accepted(H + "(real a 1) (real|none v (h a))")
        assert value(H + "(real|none v (h -1))", "v") is None
        assert value(H + "(real|none v (h 2))", "v") == 2

    def test_the_body_of_a_function_whose_result_type_includes_none_holds_a_check(self):
        (h,) = mtpc(H + "(real a 1) (real|none v (h a))")["functions"]
        assert h["body"][0] == "check"

    def test_the_body_of_a_function_whose_result_type_has_no_none(self):
        compile_error("(func[(real (>= 0))] h ((real x)) x)")

    @LIST_ITEM_CONDITION
    def test_an_item_of_a_list(self):
        compile_error("(real a 1) (list[(real (>= 0))] xs {a 1})")

    def test_an_item_of_a_list_that_is_proved(self):
        accepted("(real a 1) (list[(real (>= 0))] xs {(abs a) 1})")

    def test_a_value_that_a_writer_writes(self):
        accepted("(real a 1) (real k 0 (>= 0)) (button b (animation (move k (to a) (duration 0))))")
