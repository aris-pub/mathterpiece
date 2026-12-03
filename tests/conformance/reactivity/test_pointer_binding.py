"""Conformance tests of the rule pointer-binding (docs/spec/reactivity.md).

Which point the runtime binds to the name is checked with the runtime."""

from ._shared import accepted, canvas, compile_error, display, pytest, rule

DRAG = "(on-drag c (as ptr) (move k (to ptr.x) (duration 0)))"


@rule("pointer-binding")
class TestPointerBinding:
    def test_the_name_is_bound_in_the_movement_of_an_on_drag(self):
        accepted(canvas(DRAG))

    def test_the_name_is_bound_in_the_movement_of_an_on_click(self):
        accepted(canvas("(on-click g (as pointer) (move c.pos (to pointer) (duration 0.3)))"))

    def test_the_name_is_bound_in_the_movement_of_an_on_pointermove_with_no_source(self):
        accepted(canvas("(on-pointermove (as ptr) (move q (to ptr) (duration 0)))"))

    def test_the_value_of_the_name_is_a_point(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as ptr) (move k (to ptr) (duration 0)))"))

    def test_the_name_is_bound_only_in_the_movement(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as ptr) (move k (to ptr.x) (duration 0)) (<= k ptr.y))"))

    def test_with_no_as_no_name_reads_the_pointer(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (move k (to pointer.x) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-click", "on-enter"])
    def test_with_no_as_a_listener_reads_no_pointer(self, kind):
        compile_error(canvas(f"({kind} c (move k (to pointer.x) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-click", "on-enter", "on-leave"])
    def test_a_listener_on_a_term_has_no_name_for_the_pointer(self, kind):
        accepted(display(f"({kind} f.t (move k (to 1)))"))
        compile_error(display(f"({kind} f.t (as q) (move k (to q.x)))"))

    def test_as_takes_a_name(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as 3) (move k (to 1) (duration 0)))"))
