"""Conformance tests of the rule touch-enter-leave (docs/spec/reactivity.md).

Which listeners a press of a finger triggers is checked with the runtime. The compiler writes an
on-enter and an on-leave of one shape as two listeners with that shape, which a finger and a mouse
trigger alike."""

from ._shared import MOVE, canvas, listener, mtpc, rule


@rule("touch-enter-leave")
class TestTouchEnterLeave:
    def test_an_on_enter_and_an_on_leave_of_one_shape(self):
        d = mtpc(canvas(f"(on-enter c {MOVE}) (on-leave c (move k (to 0) (duration 1)))"))
        enter, leave = listener(d, "on-enter"), listener(d, "on-leave")
        assert d["objects"][enter["source"]]["name"] == "c"
        assert enter["source"] == leave["source"]
