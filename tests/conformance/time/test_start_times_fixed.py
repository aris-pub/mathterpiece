"""Conformance tests of the rule start-times-fixed (docs/spec/time.md).

That no rejected write and no cancelled writer moves a start is checked with the runtime. The
compiler writes the duration of every movement inside a group as a number, so that the runtime
can fix every start when the group starts."""

from ._shared import GROUPS, K, effect, moves, mtpc, rule


@rule("start-times-fixed")
class TestStartTimesFixed:
    @GROUPS
    def test_every_duration_is_a_number(self):
        d = mtpc(
            K + "(scene s (circle c (x k) (r 1))) (canvas v s (on-drag c c.x))"
            " (play p (in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 1))))"
        )
        assert [step[3] for step in moves(effect(d, "p"))] == [1, 1]
