"""Conformance tests of the rule writer-time (docs/spec/time.md).

How the time of a writer grows is checked with the runtime. The compiler writes each wait and each
duration into the .mtpc in seconds, the unit of the time of a writer."""

from ._shared import button, effect, moves, mtpc, rule


@rule("writer-time")
class TestWriterTime:
    def test_a_wait_and_a_duration_are_written_in_seconds(self):
        d = mtpc(button("(in-order (wait 0.5) (move k (to 1) (duration 2)))"))
        steps = effect(d)
        assert ["wait", 0.5] in steps
        assert [step[3] for step in moves(steps)] == [2]
