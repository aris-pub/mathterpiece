"""Conformance tests of the rule pointer-binding (docs/spec/reactivity.md).

Which point the runtime binds to the name is checked with the runtime."""

from ._shared import accepted, canvas, compile_error, display, mtpc, pytest, rule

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


@rule("pointer-binding")
class TestTheToOfAnOnPointermove:
    """The .mtpc holds the to of the movement, which reads the position of the pointer."""

    def listener(self, src: str) -> dict:
        d = mtpc(canvas(src))
        (found,) = [o for o in d["objects"] if o["kind"] == "on-pointermove"]
        return found

    @pytest.mark.parametrize("source", ["c", ""])
    def test_a_part_of_the_pointer(self, source):
        move = self.listener(f"(on-pointermove {source} (as q) (move k (to q.x) (duration 0)))")
        assert move["map"]["bound"][0] == "part"
        assert move["map"]["bound"][2] == ["local", "point", "pointer"]

    def test_the_pointer_itself(self):
        written = {"type": "point", "bound": ["local", "point", "pointer"], "deps": []}
        for src in ("c (as at) (move q (to at) (duration 0))", "q"):
            assert self.listener(f"(on-pointermove {src})")["map"] == written

    def test_a_known_value(self):
        move = self.listener("(on-pointermove c (move k (to 3) (duration 0)))")
        assert move["map"]["free"] == 3
