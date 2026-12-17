"""Conformance tests of the rule absent-target (docs/spec/time.md).

That the movement writes to nothing is checked with the runtime. The compiler accepts a movement
to an attribute of a shape that may not exist, and writes the shape as its target."""

from ._shared import K, effect, moves, mtpc, rule, target

SOME = "(bool on true) (scene s (circle|none c (r 1)) (exists-when c on))\n"


@rule("absent-target")
class TestAbsentTarget:
    def test_a_movement_to_a_shape_with_an_exists_when(self):
        d = mtpc(K + SOME + "(button b (move c.r (to 3) (duration 1)))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("c", "r")

    def test_a_movement_to_a_copy_of_a_foreach_over_a_count(self):
        d = mtpc(
            K + "(int n 3 (>= 0) (<= 5)) (scene s (foreach i n (circle @'d-{i}' (r 1))))"
            " (button b (move d-4.r (to 3) (duration 1)))"
        )
        (step,) = moves(effect(d))
        assert target(d, step) == ("d-4", "r")
