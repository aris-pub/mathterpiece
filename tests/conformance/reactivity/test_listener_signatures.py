"""Conformance tests of the rule listener-signatures (docs/spec/reactivity.md)."""

from ._shared import (
    AS,
    GROUPS,
    INSTANT,
    INSTANT_GROUP,
    MOVE,
    MOVEMENT_REQUIRED,
    STOP_PROPAGATION,
    TERM_DRAG,
    accepted,
    canvas,
    compile_error,
    display,
    pytest,
    rejected,
    rule,
)

DRAG = "(on-drag c (as p) (move c.pos (to p) (duration 0)))"
POINTERMOVE = "(on-pointermove c (as p) (move q (to p) (duration 0)))"


@rule("listener-signatures")
class TestListenerSignatures:
    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_listener_on_a_shape(self, kind):
        accepted(canvas(f"({kind} c {MOVE})"))
        accepted(canvas(f"({kind} g {MOVE})"))

    @AS
    def test_an_on_drag_and_an_on_pointermove_on_a_shape(self):
        accepted(canvas(DRAG))
        accepted(canvas(POINTERMOVE))

    @AS
    def test_an_on_pointermove_with_no_source(self):
        accepted(canvas("(on-pointermove (as p) (move q (to p) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-click", "on-enter", "on-leave"])
    def test_a_listener_on_a_term(self, kind):
        accepted(display(f"({kind} f.t {MOVE})"))

    @TERM_DRAG
    def test_an_on_drag_on_a_term(self):
        accepted(display("(on-drag f.t (as p) (move k (to p.x) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-release", "on-dragstart", "on-dragend"])
    def test_a_listener_that_takes_no_term(self, kind):
        compile_error(display(f"({kind} f.t {MOVE})"))

    def test_an_on_pointermove_on_a_term(self):
        rejected(display("(on-pointermove f.t (as p) (move k (to p.x) (duration 0)))"))

    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_source_that_is_not_a_shape(self, kind):
        compile_error(canvas(f"({kind} k {MOVE})"))

    @MOVEMENT_REQUIRED
    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_listener_needs_a_movement(self, kind):
        accepted(canvas(f"({kind} c {MOVE})"))
        compile_error(canvas(f"({kind} c)"))
        compile_error(canvas(f"({kind} c (active true))"))

    @INSTANT
    def test_the_movement_of_an_on_drag_is_an_instant(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as p) (move c.pos (to p) (duration 1)))"))

    @INSTANT_GROUP
    def test_a_movement_group_of_duration_0_is_an_instant(self):
        accepted(
            canvas(
                "(on-drag c (as p) (at-once (move c.x (to p.x) (duration 0))"
                " (move k (to p.y) (duration 0))))"
            )
        )
        compile_error(
            canvas("(on-drag c (as p) (in-order (move c.x (to p.x) (duration 0)) (wait 1)))")
        )

    @AS
    def test_the_movement_of_an_on_pointermove_is_an_instant(self):
        accepted(canvas(POINTERMOVE))
        compile_error(canvas("(on-pointermove c (as p) (move q (to p) (duration 1)))"))

    @GROUPS
    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_any_other_listener_takes_any_movement(self, kind):
        accepted(canvas(f"({kind} c (in-order {MOVE} (wait 1) (move j (to 1) (duration 2))))"))

    @pytest.mark.parametrize("kind", STOP_PROPAGATION)
    def test_stop_propagation(self, kind):
        accepted(canvas(f"({kind} c {MOVE} (stop-propagation true))"))

    @AS
    def test_stop_propagation_on_an_on_pointermove(self):
        accepted(
            canvas("(on-pointermove c (as p) (move q (to p) (duration 0)) (stop-propagation true))")
        )

    @pytest.mark.parametrize("kind", ["on-enter", "on-leave"])
    def test_no_stop_propagation_on_an_on_enter_and_an_on_leave(self, kind):
        compile_error(canvas(f"({kind} c {MOVE} (stop-propagation true))"))

    def test_no_stop_propagation_on_an_on_drag(self):
        compile_error(canvas("(on-drag c c.pos (stop-propagation true))"))
