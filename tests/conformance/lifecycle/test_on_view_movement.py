"""Conformance tests of the rule on-view-movement (docs/spec/lifecycle.md)."""

from ._shared import SCENE, accepted, canvas, compile_error, rule

ROUND = "(move k (to 1) (duration 1)) (move k (to 0) (duration 1))"
ENDLESS = f"(in-order (rounds none) {ROUND})"


@rule("on-view-movement")
class TestOnViewMovement:
    def test_an_on_view_whose_movement_loops_without_end(self):
        accepted(canvas(f"(on-view (in-order (rounds 2) {ROUND}))"))
        compile_error(canvas(f"(on-view {ENDLESS})"))

    def test_an_on_view_whose_movement_holds_a_group_that_loops_without_end(self):
        accepted(canvas(f"(on-view (at-once (move j (to 1) (duration 1)) (in-order {ROUND})))"))
        compile_error(canvas(f"(on-view (at-once (move j (to 1) (duration 1)) {ENDLESS}))"))
        compile_error(
            canvas(f"(on-view (in-order (move j (to 1) (duration 1)) (at-once {ENDLESS})))")
        )

    def test_an_on_ready_may_loop_without_end(self):
        accepted(canvas(f"(on-ready {ENDLESS})"))

    def test_an_on_view_whose_movement_is_an_animation_that_loops_without_end(self):
        accepted(f"{SCENE}(animation spin () {ROUND}) (canvas v s (on-view (spin)))")
        compile_error(f"{SCENE}(animation spin () {ENDLESS}) (canvas v s (on-view (spin)))")

    def test_an_on_view_whose_movement_is_a_call_of_a_function(self):
        for given in ("1", "j"):
            use = f"(canvas v s (on-view (spin {given})))"
            body = "(in-order (rounds {}) (move k (to x) (duration 1)) (move k (to 0)))"
            accepted(f"{SCENE}(func[movement] spin ((real x)) {body.format(2)}) {use}")
            compile_error(f"{SCENE}(func[movement] spin ((real x)) {body.format('none')}) {use}")
