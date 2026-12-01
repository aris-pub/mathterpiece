"""Conformance tests of the rule on-view-reads-no-target (docs/spec/lifecycle.md)."""

from ._shared import GROUPS, SCENE, TEMPLATE, accepted, canvas, compile_error, pytest, rule

GO = "(animation go ((real t)) (move k (to t) (duration 1))) "


@rule("on-view-reads-no-target")
class TestOnViewReadsNoTarget:
    def test_a_to_that_reads_another_container(self):
        accepted(canvas("(on-view (move k (to j) (duration 1)))"))

    @pytest.mark.parametrize("to", ["k", "(+ k 1)", "(* 2 k)"])
    def test_a_to_that_reads_the_target(self, to):
        compile_error(canvas(f"(on-view (move k (to {to}) (duration 1)))"))

    def test_a_to_that_reads_a_container_that_depends_on_the_target(self):
        compile_error(
            f"{SCENE}(real m (* 2 k)) (canvas v s (on-view (move k (to m) (duration 1))))"
        )

    @GROUPS
    def test_a_movement_held_by_a_group(self):
        accepted(
            canvas("(on-view (in-order (move j (to 1) (duration 1)) (move k (to j) (duration 1))))")
        )
        compile_error(
            canvas("(on-view (in-order (move j (to 1) (duration 1)) (move k (to k) (duration 1))))")
        )

    @TEMPLATE
    def test_a_movement_of_an_animation_after_the_expand_step(self):
        accepted(f"{SCENE}{GO}(canvas v s (on-view (go j)))")
        compile_error(f"{SCENE}{GO}(canvas v s (on-view (go k)))")

    def test_an_on_ready_may_read_its_target(self):
        accepted(canvas("(on-ready (move k (to (+ k 1)) (duration 1)))"))
