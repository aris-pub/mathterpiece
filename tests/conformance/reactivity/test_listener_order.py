"""Conformance tests of the rule listener-order (docs/spec/reactivity.md).

The order in which the runtime triggers the listeners of one action is checked with the runtime.
The compiler writes each listener of one shape into the .mtpc, so that the runtime can trigger
each of them at its own event."""

from ._shared import MOVE, canvas, mtpc, rule


@rule("listener-order")
class TestListenerOrder:
    def test_the_listeners_of_a_release_on_one_shape(self):
        kinds = ["on-click", "on-dragend", "on-release"]
        d = mtpc(canvas(" ".join(f"({kind} c {MOVE})" for kind in kinds)))
        assert sorted(o["kind"] for o in d["objects"] if o["kind"] in kinds) == kinds

    def test_an_on_enter_and_an_on_leave_on_a_shape_and_on_its_group(self):
        kinds = ["on-enter", "on-leave"]
        d = mtpc(canvas(" ".join(f"({kind} {s} {MOVE})" for kind in kinds for s in "ag")))
        sources = {o["kind"]: set() for o in d["objects"] if o["kind"] in kinds}
        for o in d["objects"]:
            if o["kind"] in kinds:
                sources[o["kind"]].add(d["objects"][o["source"]]["name"])
        assert sources == {"on-enter": {"a", "g"}, "on-leave": {"a", "g"}}
