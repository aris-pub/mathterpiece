"""Conformance tests of the rule written-values (docs/spec/well-formedness.md)."""

from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ._shared import (
    CompileError,
    accepted,
    compile_error,
    examples,
    given,
    pytest,
    rule,
    st,
)


def button(target: str, to: str, duration: str = "0") -> str:
    return f"(button b (move {target} (to {to}) (duration {duration})))"


@rule("written-values")
class TestWrittenValues:
    def test_a_value_that_may_break_the_conditions_of_its_target(self):
        accepted("(real a 1) (real k 1 (>= 0) (<= 2)) " + button("k", "(* 3 a)"))

    @examples(50)
    @given(st.floats(-1e100, 1e100))
    def test_a_known_value_is_checked_against_the_conditions_of_its_target(self, x):
        src = "(real k 1 (>= 0) (<= 2)) " + button("k", repr(x), "1")
        if 0 <= x <= 2:
            accepted(src)
        else:
            compile_error(src)

    def test_the_error_names_the_value_the_target_and_the_condition(self):
        with pytest.raises(CompileError, match=r"\b5\b.*\bm\b.*\(<= 3\)") as e:
            prove_forms(parse("(int m 1 (>= 0) (<= 3)) " + button("m", "5", "1")))
        assert "written-values" in e.value.rules

    @pytest.mark.parametrize(
        "src",
        [
            "(int m 1 (>= 0) (<= 3)) (button b (jump m 5))",
            "(int m 1 (>= 0) (<= 3)) (button b (move m (from 7) (to 2) (duration 1)))",
            "(int m 1 (>= 0) (<= 3)) (int k const@-1) " + button("m", "k", "1"),
            "(int m 1 (>= 0) (<= 3)) (button b (in-order (jump m 1) (move m (to 4) (duration 1))))",
            "(int m 1 (>= 0) (<= 3)) (button b (in-order (foreach i 5 (jump m i))))",
            "(scene s (circle c (r 1))) " + button("c.opacity", "2", "1"),
            "(scene s (circle c (r 1))) " + button("c.r", "-1", "1"),
        ],
    )
    def test_a_jump_a_from_and_a_known_to_that_break_the_conditions(self, src):
        with pytest.raises(CompileError) as e:
            prove_forms(parse(src))
        assert "written-values" in e.value.rules

    @pytest.mark.parametrize(
        "src",
        [
            "(int m 1 (>= 0) (<= 3)) (animation go ((int v)) (move m (to v) (duration 1)))"
            " (button b (go 5))",
            "(int m 1 (>= 0) (<= 3)) (animation go ((int v)) (move m (from v) (to 1) (duration 1)))"
            " (button b (go -2))",
            "(int m 1 (>= 0) (<= 3)) (animation go ((int v 9)) (jump m v)) (button b (go))",
            "(scene s (circle c (r 1)))"
            " (animation fade ((circle who) (real o)) (move who.opacity (to o) (duration 1)))"
            " (button b (fade c 2))",
        ],
    )
    def test_an_argument_of_an_animation_that_ends_up_as_a_written_value(self, src):
        with pytest.raises(CompileError) as e:
            prove_forms(parse(src))
        assert "written-values" in e.value.rules

    @pytest.mark.parametrize(
        "src",
        [
            "(int m 1 (>= 0) (<= 3)) (animation go ((int v)) (move m (to v) (duration 1)))"
            " (button b (go 2))",
            "(int m 1 (>= 0) (<= 3)) (int a 9) (animation go ((int v)) (jump m v))"
            " (button b (go a))",
            "(int m 1 (>= 0) (<= 3)) (int a 9) (button b (jump m a))",
            "(int m 1 (>= 0) (<= 3)) (button b (in-order (foreach i 4 (jump m i))))",
            # The test of the if narrows m in each branch, and the declared conditions of m are
            # those that count.
            "(int m 1 (>= 0) (<= 9)) (button b (if (> m 2) (jump m 1) (jump m 5)))",
        ],
    )
    def test_a_value_known_only_while_drawing_or_inside_the_conditions(self, src):
        accepted(src)

    def test_a_slider_whose_ends_lie_outside_the_conditions(self):
        accepted("(real k 1 (>= 0) (<= 2)) (slider sl k (from -5) (to 5))")

    def test_a_drag_that_writes_the_pointer(self):
        accepted(
            "(real k 1 (>= 0) (<= 2)) (scene s (circle c (r 1)))"
            " (canvas v s (on-drag c (as pointer) (move k (to pointer.x))))"
        )

    @pytest.mark.parametrize(
        "src",
        [
            "((list[real] (length 2)) xs {1 2}) " + button("xs", "{1 2 3}"),
            "(string t 'a' (one-of 'a' 'b')) " + button("t", "'c'"),
            "(int n 1 (>= 0) (<= 3)) " + button("n", "7", "1"),
            "(list[(int (<= 3))] xs {1 2}) " + button("xs", "{1 5}"),
        ],
    )
    def test_the_length_and_the_choices_are_conditions_too(self, src):
        with pytest.raises(CompileError) as e:
            prove_forms(parse(src))
        assert "written-values" in e.value.rules

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) ((list[real] (length 2)) xs {1 2}) " + button("xs", "{1 2 a}"),
            "(string q 'c') (string t 'a' (one-of 'a' 'b')) " + button("t", "q"),
        ],
    )
    def test_a_length_or_a_choice_known_only_while_drawing(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(int n 1) " + button("n", "2.5"),
            "(real a 1) (int n 1) " + button("n", "a", "1"),
            "(real k 1 (>= 0) (<= 2)) " + button("k", "'x'"),
            "(list[real] xs {1 2}) " + button("xs", "{'a'}"),
        ],
    )
    def test_a_value_whose_type_without_conditions_does_not_fit(self, src):
        compile_error(src)
