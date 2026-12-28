"""Conformance tests of the rule step-count (docs/spec/time.md).

The count that a play or a stepper shows is checked with the runtime. The compiler writes the
`buttons` of a play and the step at which a play or a stepper starts into the .mtpc."""

from ._shared import K, mtpc, obj, rule

STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"


@rule("step-count")
class TestStepCount:
    def test_a_play_with_buttons(self):
        d = mtpc(K + f"(play p {STEPS} (buttons true))")
        assert obj(d, "p")["attrs"]["buttons"]["free"] is True
