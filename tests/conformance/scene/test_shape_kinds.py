"""Conformance tests of the rule shape-kinds (docs/spec/scene.md).

What the runtime draws for each kind of shape is not in the .mtpc beyond the kind and the
attributes, so these tests check what the compiler accepts: the number of the controls of a bezier,
and the attributes that the runtime draws with."""

from ._shared import BEZIER, SHAPES, accepted, compile_error, mtpc, obj, pytest, rule, scene


@rule("shape-kinds")
class TestShapeKinds:
    @pytest.mark.parametrize("kind", SHAPES)
    def test_the_kind_of_each_shape_is_in_the_compiled_model(self, kind):
        assert obj(mtpc(scene(SHAPES[kind])), "k")["kind"] == kind

    @BEZIER
    def test_a_bezier_is_its_own_kind(self):
        assert obj(mtpc(scene("(bezier k)")), "k")["kind"] == "bezier"

    @BEZIER
    def test_a_bezier_with_one_control_or_two(self):
        accepted(scene("(bezier k (controls {[0.5 1]}))"))
        accepted(scene("(bezier k (controls {[0.5 1] [1 1]}))"))

    def test_a_bezier_with_no_control_or_three(self):
        compile_error(scene("(bezier k (controls (as list[point] {})))"))
        compile_error(scene("(bezier k (controls {[0 1] [1 1] [2 1]}))"))

    @BEZIER
    def test_controls_whose_number_is_known_when_compiling(self):
        accepted("(list[point] ps {[0 1]} (length 1)) " + scene("(bezier k (controls ps))"))

    def test_controls_whose_number_is_not_known_when_compiling(self):
        compile_error("(list[point] ps {[0 1]}) " + scene("(bezier k (controls ps))"))

    @pytest.mark.parametrize("kind", ["line", "polyline", "arc"])
    def test_a_shape_with_no_inside_takes_a_fill(self, kind):
        accepted(scene(f"{SHAPES[kind][:-1]} (fill #'ff0000'))"))

    def test_a_rect_with_rounded_corners(self):
        accepted(scene("(rect k (width 4) (height 2) (rx 3) (ry 0.5))"))

    def test_an_arc_from_a_larger_angle_to_a_smaller_one(self):
        accepted(scene("(arc k (from 90) (to 0))"))

    def test_a_ring_whose_width_is_its_radius_or_more(self):
        accepted(scene("(ring k (r 1) (width 2))"))

    def test_a_text_with_spaces_tabs_and_line_feeds(self):
        accepted(scene("(text k 'a  b\tc\\nd')"))
