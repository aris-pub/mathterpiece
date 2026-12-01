"""Conformance tests of the rule frames (docs/spec/scene.md).

The runtime applies the frames, so these tests check what the compiler accepts for them, and the
frame attributes that it writes in the .mtpc."""

from ._shared import (
    FRAMES,
    accepted,
    compile_error,
    free,
    mtpc,
    pytest,
    rule,
    same_meaning,
    scene,
    writes,
)

FRAME_ITEMS = ["(shift-x 1)", "(shift-y 1)", "(rotate 30)", "(scale-x 2)", "(scale-y -1)"]

HOLDERS = {
    "shape": lambda item: scene(f"(circle k {item})"),
    "group": lambda item: scene(f"(group k {item} (circle c))"),
    "scene": lambda item: f"(scene k {item} (circle c))",
}


@rule("frames")
class TestFrames:
    @FRAMES
    @pytest.mark.parametrize("holder", HOLDERS)
    @pytest.mark.parametrize("item", FRAME_ITEMS)
    def test_the_frame_attributes(self, holder, item):
        attr, number = item[1:-1].split()
        assert free(mtpc(HOLDERS[holder](item)), "k", attr) == float(number)

    @FRAMES
    @pytest.mark.parametrize("holder", ["shape", "group"])
    def test_shift_sets_shift_x_and_shift_y(self, holder):
        same_meaning(HOLDERS[holder]("(shift [1 2])"), HOLDERS[holder]("(shift-x 1) (shift-y 2)"))

    @pytest.mark.parametrize("holder", HOLDERS)
    @pytest.mark.parametrize("item", ["(shift-x 3)", "(shift-y 3)"])
    def test_shift_with_shift_x_or_shift_y(self, holder, item):
        compile_error(HOLDERS[holder](f"(shift [1 2]) {item}"))

    @FRAMES
    def test_the_frame_of_a_group_leaves_the_attributes_of_its_members(self):
        d = mtpc(scene("(group g (shift-x 5) (circle p (x 1)))"))
        assert free(d, "g", "shift-x") == 5
        assert free(d, "p", "x") == 1

    @FRAMES
    def test_a_frame_attribute_is_written_to_on_its_own(self):
        accepted("(real a 1) " + scene("(circle k (shift-x a))") + writes("k.rotate", "90", "k"))
