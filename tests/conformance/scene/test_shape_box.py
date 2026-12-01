"""Conformance tests of the rule shape-box (docs/spec/scene.md).

The runtime works out the box of a shape, so these tests check what the compiler accepts for it:
the built-in functions that read the box of every kind of shape, and the rows that place their
members by their boxes."""

from ._shared import BEZIER, SHAPES, TEXT_BOX, accepted, pytest, rule, scene

BOX_POINTS = ["top", "bottom", "left", "right", "top-left", "top-right", "bottom-left"]


@rule("shape-box")
class TestShapeBox:
    @pytest.mark.parametrize("kind", [kind for kind in SHAPES if kind != "text"])
    def test_every_kind_of_shape_has_a_box(self, kind):
        accepted(scene(SHAPES[kind]) + " (point v (bottom-right k))")

    @TEXT_BOX
    def test_a_text_has_a_box(self):
        accepted(scene("(text k 'a')") + " (point v (bottom-right k))")

    @BEZIER
    def test_a_bezier_has_a_box(self):
        accepted(scene("(bezier k)") + " (point v (bottom-right k))")

    @pytest.mark.parametrize("point", BOX_POINTS)
    def test_the_points_of_the_box_of_a_group(self, point):
        accepted(scene("(group k (circle a) (rect b (x 3)))") + f" (point v ({point} k 0.5))")

    def test_a_row_places_shapes_of_every_kind_that_has_a_box(self):
        shapes = " ".join(s.replace(" k", "_", 1) for kind, s in SHAPES.items() if kind != "text")
        accepted(scene(f"(row g {shapes})"))
