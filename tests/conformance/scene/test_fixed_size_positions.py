"""Conformance tests of the rule fixed-size-positions (docs/spec/scene.md).

The runtime evaluates a read of a position, so these tests check the containers that the compiler
lists for such a read in the .mtpc: the read depends on the shift of the group, and on no attribute
of the member."""

from ._shared import (
    FIXED_POSITIONS,
    FRAMES,
    accepted,
    deps,
    mtpc,
    rule,
    scene,
)

GRIP = scene("(group grip (fixed-size true) (circle c (x 10) (y 3) (r 6)))")

SHIFTED = scene("(group grip (shift [1 2]) (fixed-size true) (circle c (x 10) (r 6)))")


@rule("fixed-size-positions")
class TestFixedSizePositions:
    @FIXED_POSITIONS
    def test_a_read_outside_the_group_does_not_depend_on_the_member(self):
        read = deps(mtpc(GRIP + " (point v c.pos)"), "v")
        assert ["c", "x"] not in read and ["c", "y"] not in read

    @FRAMES
    def test_a_read_outside_the_group_is_the_shift_of_the_group(self):
        read = deps(mtpc(SHIFTED + " (point v c.pos)"), "v")
        assert ["grip", "shift-x"] in read and ["grip", "shift-y"] in read
        assert ["c", "x"] not in read

    def test_the_box_of_the_group_does_not_depend_on_its_members(self):
        read = deps(mtpc(GRIP + " (point v (top-right grip))"), "v")
        assert not [r for r in read if r[0] == "c"]

    @FRAMES
    def test_the_box_of_the_group_is_the_point_at_its_shift(self):
        read = deps(mtpc(SHIFTED + " (point v (top-right grip))"), "v")
        assert ["grip", "shift-x"] in read and ["grip", "shift-y"] in read

    def test_a_row_places_a_fixed_size_group(self):
        accepted(
            scene(
                "(row r (gap 0.5) (circle a (r 1)) (group h (fixed-size true) (circle_ (r 6)))"
                " (circle b (r 1)))"
            )
        )

    def test_a_read_inside_the_group(self):
        accepted(scene("(group grip (fixed-size true) (circle c (x 10)) (circle d (x c.x)))"))
