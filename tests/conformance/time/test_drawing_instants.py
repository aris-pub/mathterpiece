"""Conformance tests of the rule drawing-instants (docs/spec/time.md).

The instants at which the runtime executes a movement are checked with the runtime. The compiler
writes each duration into the .mtpc in seconds, the unit of the time of a writer."""

from ._shared import button, effect, group, mtpc, rule


@rule("drawing-instants")
class TestDrawingInstants:
    def test_a_duration_is_written_in_seconds(self):
        d = mtpc(button("(in-order (move k (to 1) (duration 0.25)) (wait 1.5) (jump j 1))"))
        members = [m[2] for m in group(effect(d))["members"]]
        assert [m["duration"] for m in members] == [0.25, 1.5, 0]
        assert members[1]["target"] is None
