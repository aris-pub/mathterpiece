"""Conformance tests of the rule variant-shapes (docs/spec/scene.md)."""

from ._shared import accepted, compile_error, free, mtpc, obj, rule, scene, writes

SQUARE = "(variant square ((real side 1 (>= 0))) (rect_ (width side) (height side))) "


@rule("variant-shapes")
class TestVariantShapes:
    def test_the_shape_of_the_variant(self):
        d = mtpc(SQUARE + scene("(square q (side 2) (fill #'008080'))"))
        assert obj(d, "q")["kind"] == "rect"
        assert free(d, "q", "side") == 2
        assert free(d, "q", "fill") == [0, 128 / 255, 128 / 255, 1]

    def test_an_attribute_that_the_shape_sets_follows_the_parameter(self):
        d = mtpc(SQUARE + scene("(square q (side 2))"))
        assert "bound" in obj(d, "q")["attrs"]["width"]
        assert "bound" in obj(d, "q")["attrs"]["height"]

    def test_a_parameter_with_no_argument_holds_its_default(self):
        assert free(mtpc(SQUARE + scene("(square q)")), "q", "side") == 1

    def test_the_named_arguments_of_the_kind_of_the_shape(self):
        accepted(SQUARE + scene("(square q (side 2) (x 3) (stroke #'000000') (rx 0.2))"))

    def test_a_named_argument_that_the_kind_does_not_have(self):
        compile_error(SQUARE + scene("(square q (r 2))"))

    def test_each_parameter_is_an_attribute(self):
        src = SQUARE + scene("(square q (side 2))")
        accepted(src + " (real v q.side) (real w q.width)")
        accepted(src + writes("q.side", "3", "q"))
