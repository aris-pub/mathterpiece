"""Conformance tests of the rule writer-guards (docs/spec/well-formedness.md)."""

from ._shared import (
    GUARD_LIMIT,
    GUARD_ORDER,
    accepted,
    compile_error,
    examples,
    given,
    pytest,
    rule,
    st,
)

GUARD_OPS = ["<", "<=", ">", ">="]

OTHER_OPS = ["=", "!=", "and", "or", "+", "min"]


def drag(*guards: str, before: str = "") -> str:
    return (
        f"{before}(scene s (circle c (r 1)) (circle d (r 1) (x 3)))"
        f" (canvas v s (on-drag c c.pos {' '.join(guards)}))"
    )


def button(guard: str, before: str = "(real k 0) ") -> str:
    return f"{before}(button b (animation (move k (to 3) (duration 1))) {guard})"


@rule("writer-guards")
class TestGuardForms:
    @examples(20)
    @given(st.sampled_from(GUARD_OPS), st.sampled_from(["c.x", "c.y"]), st.integers(-9, 9))
    def test_a_comparison_of_a_written_container_with_a_limit(self, op, target, limit):
        accepted(drag(f"({op} {target} {limit})"))

    def test_several_guards_on_the_x_and_the_y(self):
        accepted(drag("(<= c.x 5)", "(>= c.y 0)"))

    @pytest.mark.parametrize("target", ["c.pos.x", "c.pos[0]", "c.pos.y", "c.pos[1]"])
    def test_a_part_of_the_pos_is_the_x_or_the_y(self, target):
        accepted(drag(f"(<= {target} 5)"))

    @pytest.mark.parametrize("op", OTHER_OPS)
    def test_any_other_head(self, op):
        compile_error(drag(f"({op} c.x 5)"))

    def test_a_guard_that_is_not_a_form(self):
        compile_error(drag("true"))

    def test_two_comparisons_joined_by_and(self):
        compile_error(drag("(and (<= c.x 5) (>= c.y 0))"))

    @pytest.mark.parametrize(
        "guard, before", [("(<= c.r 5)", ""), ("(<= d.x 5)", ""), ("(<= k 5)", "(real k 1) ")]
    )
    def test_a_container_that_the_writer_does_not_write_to(self, guard, before):
        compile_error(drag(guard, before=before))

    @GUARD_ORDER
    def test_the_limit_written_first(self):
        compile_error(drag("(>= 5 c.x)"))

    def test_a_guard_of_a_control(self):
        accepted(button("(<= k 2)"))
        accepted(
            "(real k 0) (slider sl (animation (move k (from 0) (to 3) (duration 0))) (<= k 2))"
        )

    def test_a_guard_of_a_control_on_a_container_that_it_does_not_write_to(self):
        compile_error(button("(<= j 2)", "(real k 0) (real j 0) "))


@rule("writer-guards")
class TestLimits:
    @pytest.mark.parametrize(
        "guard, before",
        [
            ("(<= c.x 5)", ""),
            ("(<= c.x k)", "(real k 1) "),
            ("(<= c.x (+ c.y 1))", ""),
            ("(<= c.x d.x)", ""),
        ],
    )
    def test_a_limit_that_does_not_depend_on_the_target(self, guard, before):
        accepted(drag(guard, before=before))

    @pytest.mark.parametrize("guard", ["(<= c.x c.x)", "(<= c.x (+ c.x 1))", "(<= c.y c.pos.y)"])
    def test_a_limit_that_reads_the_target(self, guard):
        compile_error(drag(guard))

    @GUARD_LIMIT
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c (r 1)) (circle d (r 1) (x c.x)))"
            " (canvas v s (on-drag c c.pos (<= c.x d.x)))",
            "(scene s (circle c (r 1))) (real m (+ c.x 1))"
            " (canvas v s (on-drag c c.pos (<= c.x m)))",
            "(real k 0) (real j (* 2 k))"
            " (button b (animation (move k (to 3) (duration 1))) (<= k j))",
        ],
    )
    def test_a_limit_that_reads_the_target_through_a_bound_container(self, src):
        compile_error(src)
