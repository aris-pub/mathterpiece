"""Conformance tests of the rule positions (docs/spec/scene.md).

The runtime works out the x and the y of a shape that takes points, and turns a write to them into
writes to the points, so these tests check what the compiler accepts: reads of x and y, and writes
to them when each point is free."""

from ._shared import (
    BEZIER,
    POINT_SHAPES,
    SHAPES,
    accepted,
    compile_error,
    pytest,
    rule,
    scene,
    writes,
)

POINTS = {
    "line": "(line k (from [0 0]) (to [2 0]))",
    "triangle": "(triangle k (a [0 0]) (b [3 0]) (c [0 3]))",
    "polyline": "(polyline k (points {[0 0] [1 1] [2 0]}))",
    "polygon": "(polygon k (points {[0 0] [1 1] [2 0]}))",
}

BOUND_POINT = {
    "line": "(line k (from [a 0]) (to [2 0]))",
    "triangle": "(triangle k (a [0 0]) (b [a 0]) (c [0 3]))",
    "polyline": "(polyline k (points {[0 0] [a 1] [2 0]}))",
    "polygon": "(polygon k (points {[0 0] [1 1] [a 0]}))",
}


@rule("positions")
class TestPositions:
    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_x_and_y_are_read(self, kind):
        accepted(scene(POINTS[kind]) + " (real v k.x) (real w k.y) (point p k.pos)")

    def test_a_polyline_and_a_polygon_with_no_points(self):
        accepted(scene(SHAPES["polyline"], "(polygon q)") + " (real v (+ k.x q.y))")

    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_a_write_to_x_or_y_when_each_point_is_free(self, kind):
        accepted(scene(POINTS[kind]) + writes("k.x", "3", "k"))
        accepted(scene(POINTS[kind]) + writes("k.y", "3", "k"))

    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_a_write_to_x_when_a_point_is_bound(self, kind):
        compile_error("(real a 1) " + scene(BOUND_POINT[kind]) + writes("k.x", "3", "k"))

    @pytest.mark.parametrize("kind", POINT_SHAPES)
    def test_x_and_y_are_not_arguments(self, kind):
        compile_error(scene(f"{POINTS[kind][:-1]} (x 1))"))

    @BEZIER
    def test_the_x_and_the_y_of_a_bezier(self):
        src = scene("(bezier k (from [0 0]) (to [2 0]) (controls {[1 1]}))")
        accepted(src + " (real v k.x) (real w k.y)")
        accepted(src + writes("k.x", "3", "k"))
