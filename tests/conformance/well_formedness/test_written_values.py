"""Conformance tests of the rule written-values (docs/spec/well-formedness.md)."""

from ._shared import (
    CONTROLS,
    POINTER_AS,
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
    def test_a_known_value_outside_the_conditions_of_its_target(self, x):
        accepted("(real k 1 (>= 0) (<= 2)) " + button("k", repr(x), "1"))

    @CONTROLS
    def test_a_slider_whose_ends_lie_outside_the_conditions(self):
        accepted("(real k 1 (>= 0) (<= 2)) (slider sl k (from -5) (to 5))")

    @POINTER_AS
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
        ],
    )
    def test_the_length_and_the_choices_are_conditions_too(self, src):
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
