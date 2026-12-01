"""Conformance tests of the rule none-ends (docs/spec/time.md).

That such a movement writes X1 from its start is checked with the runtime."""

from ._shared import SCENE, accepted, compile_error, rule


@rule("none-ends")
class TestNoneEnds:
    def test_a_movement_to_none_of_a_target_that_may_be_none(self):
        accepted("(real|none m 2) (button b (move m (to none) (duration 1)))")

    def test_a_movement_from_none(self):
        accepted("(real|none m none) (button b (move m (to 2) (duration 1)))")

    def test_a_movement_to_none_of_a_target_that_may_not_be_none(self):
        compile_error("(real m 2) (button b (move m (to none) (duration 1)))")

    def test_a_movement_of_a_color_to_none(self):
        accepted(SCENE + "(button b (move c.fill (to none) (duration 1)))")
