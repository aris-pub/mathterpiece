"""Conformance tests of the rule pointer-binding (docs/spec/reactivity.md).

Which point the runtime binds to the name is checked with the runtime."""

from ..support import moves
from ._shared import SCENE, accepted, canvas, compile_error, display, mtpc, pytest, rule

DRAG = "(on-drag c (as ptr) (move k (to ptr.x) (duration 0)))"


@rule("pointer-binding")
class TestPointerBinding:
    def test_the_name_is_bound_in_the_movement_of_an_on_drag(self):
        accepted(canvas(DRAG))

    def test_the_name_is_bound_in_the_movement_of_an_on_click(self):
        accepted(canvas("(on-click g (as pointer) (move c.pos (to pointer) (duration 0.3)))"))

    def test_the_name_is_bound_in_the_movement_of_an_on_pointermove_with_no_source(self):
        accepted(canvas("(on-pointermove (as ptr) (move q (to ptr) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-pointermove", "on-click"])
    def test_a_use_of_an_animation_with_no_source_reads_the_name(self, kind):
        put = "(animation put ((point at)) (move q (to at)))"
        accepted(f"{SCENE}{put} (canvas v s ({kind} (as ptr) (put ptr)))")

    def test_the_name_is_bound_in_the_movement_of_an_on_click_with_no_source(self):
        accepted(canvas("(on-click (as ptr) (move q (to ptr) (duration 0.3)))"))
        compile_error(canvas("(on-click (as ptr) (move k (to ptr)))"))
        compile_error(canvas("(on-click (as ptr) (move q (to ptr)) (<= k ptr.y))"))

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


@rule("pointer-binding")
class TestTheToOfAnOnPointermove:
    """The .mtpc holds the to of the movement, which reads the position of the pointer."""

    def listener(self, src: str) -> dict:
        d = mtpc(canvas(src))
        (found,) = [o for o in d["objects"] if o["kind"] == "on-pointermove"]
        (move,) = moves(found)
        return move

    @pytest.mark.parametrize("source", ["c", ""])
    def test_a_part_of_the_pointer(self, source):
        move = self.listener(f"(on-pointermove {source} (as q) (move k (to q.x) (duration 0)))")
        assert move["to"] == ["part", "real", ["local", "point", "q"], "x"]

    def test_the_pointer_itself(self):
        for src in ("c (as at) (move q (to at) (duration 0))", "q"):
            form, t, _ = self.listener(f"(on-pointermove {src})")["to"]
            assert (form, t) == ("local", "point")

    def test_a_known_value(self):
        move = self.listener("(on-pointermove c (move k (to 3) (duration 0)))")
        assert move["to"][2] == 3
