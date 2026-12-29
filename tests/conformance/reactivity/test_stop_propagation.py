"""Conformance tests of the rule stop-propagation (docs/spec/reactivity.md).

Which listeners an event triggers is checked with the runtime. The compiler writes the
stop-propagation of each listener into the .mtpc, as a bool that the runtime evaluates at the
moment of the event."""

from ._shared import MOVE, STOP_PROPAGATION, canvas, compile_error, listener, mtpc, pytest, rule


@rule("stop-propagation")
class TestStopPropagation:
    @pytest.mark.parametrize("kind", STOP_PROPAGATION)
    def test_a_listener_on_a_shape_and_one_on_its_group(self, kind):
        d = mtpc(canvas(f"({kind} a {MOVE} (stop-propagation true)) ({kind} g {MOVE})"))
        inner, outer = [o for o in d["objects"] if o["kind"] == kind]
        assert inner["attrs"]["stop-propagation"]["free"] is True
        assert outer["attrs"]["stop-propagation"]["free"] is False

    def test_a_stop_propagation_that_reads_a_variable(self):
        d = mtpc("(bool stop false) " + canvas(f"(on-click a {MOVE} (stop-propagation stop))"))
        assert "bound" in listener(d, "on-click")["attrs"]["stop-propagation"]

    def test_an_on_pointermove_on_a_shape(self):
        src = "(on-pointermove c (as p) (move q (to p) (duration 0)) (stop-propagation true))"
        assert (
            listener(mtpc(canvas(src)), "on-pointermove")["attrs"]["stop-propagation"]["free"]
            is True
        )

    def test_a_stop_propagation_is_a_bool(self):
        compile_error(canvas(f"(on-click a {MOVE} (stop-propagation 3))"))
