"""Conformance tests of the rule animation-step (docs/spec/core.md)."""

from ._shared import accepted, rule


@rule("animation-step")
class TestAnimationStep:
    def test_an_animation_as_a_step(self):
        accepted(
            "(real k 0) (animation a () (move k (to 1) (duration 1))"
            " (in-order (rounds 2) (move k (to 2) (duration 1))))"
        )
