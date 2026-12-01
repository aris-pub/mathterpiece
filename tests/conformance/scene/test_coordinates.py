"""Conformance tests of the rule coordinates (docs/spec/scene.md)."""

import math

from ._shared import accepted, example, examples, given, rule, scene, st, value

ANGLES = st.floats(min_value=-720, max_value=720)


@rule("coordinates")
class TestCoordinates:
    def test_90_degrees_points_straight_up(self):
        x, y = value("(point v (polar 1 90))", "v")
        assert abs(x) < 1e-12 and y == 1

    @examples(100)
    @example(0.0)
    @example(45.0)
    @example(180.0)
    @example(-90.0)
    @given(ANGLES)
    def test_an_angle_is_in_degrees_counterclockwise_from_the_x_axis(self, a):
        x, y = value(f"(point v (polar 1 {a!r}))", "v")
        assert math.isclose(x, math.cos(math.radians(a)), abs_tol=1e-9)
        assert math.isclose(y, math.sin(math.radians(a)), abs_tol=1e-9)

    def test_the_lengths_in_screen_pixels_are_attributes_of_shapes_and_fonts(self):
        accepted(
            "(font big (size 30)) "
            + scene(
                "(line l (stroke #'000000') (stroke-width 2) (dash {4 2} 1) (head-end 'dart')"
                " (head-size 2))",
                "(text t 'a')",
            )
        )
