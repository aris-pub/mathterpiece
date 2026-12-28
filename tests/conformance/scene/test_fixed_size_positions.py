"""Conformance tests of the rule fixed-size-positions (docs/spec/scene.md). What a read of a
position evaluates to is checked with the runtime, in
web/test/conformance/scene/fixed-size-positions.test.ts."""

from ._shared import accepted, rule, scene


@rule("fixed-size-positions")
class TestFixedSizePositions:
    def test_a_row_places_a_fixed_size_group(self):
        accepted(
            scene(
                "(row r (gap 0.5) (circle a (r 1)) (group h (fixed-size true) (circle_ (r 6)))"
                " (circle b (r 1)))"
            )
        )

    def test_a_read_inside_the_group(self):
        accepted(scene("(group grip (fixed-size true) (circle c (x 10)) (circle d (x c.x)))"))
