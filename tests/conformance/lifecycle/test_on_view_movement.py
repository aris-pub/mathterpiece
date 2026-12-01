"""Conformance tests of the rule on-view-movement (docs/spec/lifecycle.md)."""

from ._shared import ROUNDS, SCENE, TEMPLATE, accepted, canvas, compile_error, rule

ROUND = "(move k (to 1) (duration 1)) (move k (to 0) (duration 1))"
ENDLESS = f"(in-order (rounds none) {ROUND})"


@rule("on-view-movement")
class TestOnViewMovement:
    @ROUNDS
    def test_an_on_view_whose_movement_loops_without_end(self):
        accepted(canvas(f"(on-view (in-order (rounds 2) {ROUND}))"))
        compile_error(canvas(f"(on-view {ENDLESS})"))

    @ROUNDS
    def test_an_on_view_whose_movement_holds_a_group_that_loops_without_end(self):
        accepted(canvas(f"(on-view (at-once (move j (to 1) (duration 1)) (in-order {ROUND})))"))
        compile_error(canvas(f"(on-view (at-once (move j (to 1) (duration 1)) {ENDLESS}))"))
        compile_error(
            canvas(f"(on-view (in-order (move j (to 1) (duration 1)) (at-once {ENDLESS})))")
        )

    @ROUNDS
    def test_an_on_ready_may_loop_without_end(self):
        accepted(canvas(f"(on-ready {ENDLESS})"))

    @TEMPLATE
    def test_an_on_view_whose_movement_is_an_animation_that_loops_without_end(self):
        accepted(f"{SCENE}(animation spin () {ROUND}) (canvas v s (on-view (spin)))")
        compile_error(f"{SCENE}(animation spin () {ENDLESS}) (canvas v s (on-view (spin)))")
