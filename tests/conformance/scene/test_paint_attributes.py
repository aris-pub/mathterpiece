"""Conformance tests of the rule paint-attributes (docs/spec/scene.md).

What the runtime draws for each attribute is tested only through the .mtpc, which holds the value
of each attribute that the runtime reads."""

from ._shared import accepted, compile_error, free, mtpc, pytest, rule, scene, writes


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

    def test_the_types_of_dash_and_dash_offset(self):
        c = scene("(circle c (dash {4 2} 3))")
        accepted(c + " (list[real] v c.dash) (real w c.dash-offset)")
        accepted(c + " (select f c.dash (opt {1 2}) (opt {}))")

    @pytest.mark.parametrize(
        "wrong",
        [
            "(real v (+ c.dash 'x'))",
            "(string v c.dash-offset)",
            "(select f c.dash (opt 'x'))",
            "(button b (move c.dash (to 'x')))",
        ],
    )
    def test_a_value_of_another_type_than_dash_is_an_error(self, wrong):
        compile_error(scene("(circle c (dash {4 2}))") + wrong)

    def test_a_spread_of_dash_and_of_dash_offset(self):
        g = scene("(group g (circle a (dash {4 2})) (circle b (dash {1} 5)))")
        accepted(g + " (list[list[real]] v g.dash) (list[real] w g.dash-offset)")
        accepted(g + writes("g.dash", "{1 2}", "g"))
        compile_error(g + " (list[real] v g.dash)")

    @pytest.mark.parametrize("wrong", ["(dash 'x')", "(dash {1} 'x')", "(dash-offset 2)"])
    def test_the_dash_of_a_shape_declared_with_a_variant(self, wrong):
        square = "(variant sq (((real (>= 0)) side 1)) (rect_ (width side))) "
        accepted(square + scene("(sq q (dash {4 2} 1))") + "(list[real] v q.dash)")
        compile_error(square + scene(f"(sq q {wrong})"))
