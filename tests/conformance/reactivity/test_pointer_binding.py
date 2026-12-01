"""Conformance tests of the rule pointer-binding (docs/spec/reactivity.md).

Which point the runtime binds to the name is checked with the runtime."""

from ._shared import AS, accepted, canvas, compile_error, pytest, rule

DRAG = "(on-drag c (as ptr) (move k (to ptr.x) (duration 0)))"


@rule("pointer-binding")
class TestPointerBinding:
    @AS
    def test_the_name_is_bound_in_the_movement_of_an_on_drag(self):
        accepted(canvas(DRAG))

    @AS
    def test_the_name_is_bound_in_the_movement_of_an_on_click(self):
        accepted(canvas("(on-click g (as pointer) (move c.pos (to pointer) (duration 0.3)))"))

    @AS
    def test_the_name_is_bound_in_the_movement_of_an_on_pointermove_with_no_source(self):
        accepted(canvas("(on-pointermove (as ptr) (move q (to ptr) (duration 0)))"))

    @AS
    def test_the_value_of_the_name_is_a_point(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as ptr) (move k (to ptr) (duration 0)))"))

    @AS
    def test_the_name_is_bound_only_in_the_movement(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as ptr) (move k (to ptr.x) (duration 0)) (<= k ptr.y))"))

    @AS
    def test_with_no_as_no_name_reads_the_pointer(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (move k (to pointer.x) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-click", "on-enter"])
    def test_with_no_as_a_listener_reads_no_pointer(self, kind):
        compile_error(canvas(f"({kind} c (move k (to pointer.x) (duration 0)))"))

    @AS
    def test_as_takes_a_name(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as 3) (move k (to 1) (duration 0)))"))
