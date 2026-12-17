"""Conformance tests of the rule drawing-instants (docs/spec/time.md).

The instants at which the runtime executes a movement are checked with the runtime. The compiler
writes each duration into the .mtpc in seconds, the unit of the time of a writer."""

from ._shared import button, effect, moves, mtpc, rule


@rule("drawing-instants")
class TestDrawingInstants:
    def test_a_duration_is_written_in_seconds(self):
        d = mtpc(button("(in-order (move k (to 1) (duration 0.25)) (wait 1.5) (jump j 1))"))
        steps = effect(d)
        assert [step[3] for step in moves(steps)] == [0.25, 0]
        assert ["wait", 1.5] in steps
