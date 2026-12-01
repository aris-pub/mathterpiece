"""Conformance tests of the rule live-model-access (docs/spec/world-model.md).

The runtime reads and writes the live model, so these tests check what the compiler accepts: a
control and a listener may write to a free container, and a view, a variable and a shape may hold no
movement that writes to one."""

from ._shared import accepted, compile_error, rule, writes

SCENE = "(real a 1 (>= 0)) (scene s (circle c (r 1)))"

MOVE = "(move c.r (to 2) (duration 1))"


@rule("live-model-access")
class TestLiveModelAccess:
    def test_a_control_writes(self):
        accepted(SCENE + " (slider k (animation (move a (from 0) (to 2) (duration 0))))")

    def test_a_listener_writes(self):
        accepted(SCENE + writes("c.r", "2", "c"))
        accepted(SCENE + writes("a", "2", "c"))

    def test_a_canvas_holds_no_movement_outside_a_listener(self):
        compile_error(SCENE + f" (canvas v s {MOVE})")

    def test_a_readout_holds_no_movement(self):
        compile_error(SCENE + f" (readout o {MOVE})")

    def test_a_variable_and_a_shape_hold_no_movement(self):
        compile_error(SCENE + f" (real v {MOVE})")
        compile_error(f"(scene s (circle c (r 1)) (circle d (r {MOVE})))")

    def test_a_view_reads(self):
        accepted(SCENE + " (canvas v s) (readout o f'{a} {c.r}')")
