"""Conformance tests of the rule paint-attributes (docs/spec/scene.md).

What the runtime draws for each attribute is tested only through the .mtpc, which holds the value
of each attribute that the runtime reads."""

from ._shared import accepted, compile_error, free, mtpc, rule, scene, writes


@rule("paint-attributes")
class TestPaintAttributes:
    def test_dash_sets_dash_and_dash_offset(self):
        d = mtpc(scene("(circle c (stroke #'000000') (dash {4 2} 3))"))
        assert free(d, "c", "dash") == [4, 2]
        assert free(d, "c", "dash-offset") == 3

    def test_dash_with_no_offset(self):
        d = mtpc(scene("(circle c (dash {4 2}))"))
        assert free(d, "c", "dash") == [4, 2]
        assert free(d, "c", "dash-offset") == 0

    def test_with_no_dash_the_stroke_is_solid(self):
        d = mtpc(scene("(circle c (stroke #'000000'))"))
        assert free(d, "c", "dash") == []
        assert free(d, "c", "dash-offset") == 0

    def test_dash_offset_is_written_only_in_dash(self):
        compile_error(scene("(circle c (dash-offset 3))"))

    def test_a_movement_of_dash_offset(self):
        accepted(
            scene("(circle c (stroke #'000000') (dash {4 2}))") + writes("c.dash-offset", "12", "c")
        )

    def test_a_fill_of_none_and_a_fill_whose_alpha_is_0_differ(self):
        d = mtpc(scene("(circle c (fill none))", "(circle e (fill #'00000000'))"))
        assert free(d, "c", "fill") is None
        assert free(d, "e", "fill") is not None

    def test_the_stroke_is_none_by_default(self):
        assert free(mtpc(scene("(circle c)")), "c", "stroke") is None

    def test_pointer_events(self):
        d = mtpc(scene("(circle c (pointer-events false))", "(circle e)"))
        assert free(d, "c", "pointer-events") is False
        assert free(d, "e", "pointer-events") is True
