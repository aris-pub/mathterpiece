"""Conformance tests of the rule box-points (docs/spec/builtins.md).

The compiler does not fold a point on the box of a shape: the .mtpc holds it as
["anchor", T, side, e, gap, frame] (docs/spec/compiled-format.md), and the runtime works out the
point."""

from ._shared import accepted, compile_error, mtpc, obj, pytest, rule, same_meaning

SIDES = [
    "top",
    "bottom",
    "left",
    "right",
    "top-left",
    "top-right",
    "bottom-left",
    "bottom-right",
]

SCENE = "(scene s (rect p (pos [0 0]) (width 2) (height 1)))"


@rule("box-points")
class TestBoxPoints:
    @pytest.mark.parametrize("side", SIDES)
    def test_each_evaluates_to_a_point_on_the_box(self, side):
        d = mtpc(f"{SCENE} (point v ({side} p 0.05))")
        bound = obj(d, "v")["value"]["bound"]
        assert bound[0] == "anchor"
        assert bound[2] == side
        assert bound[4] == ["lit", "real", 0.05]

    @pytest.mark.parametrize("side", SIDES)
    def test_the_gap_is_0_when_left_out(self, side):
        same_meaning(f"{SCENE} (point v ({side} p))", f"{SCENE} (point v ({side} p 0))")

    @pytest.mark.parametrize("side", SIDES)
    def test_the_type_is_point(self, side):
        accepted(f"{SCENE} (point v ({side} p))")
        compile_error(f"{SCENE} (real v ({side} p))")

    @pytest.mark.parametrize(
        "args",
        ["1", "[0 0]", "p 'a'", "p [0 0]", "", "p 1 2"],
    )
    def test_the_arguments_are_a_shape_and_a_real(self, args):
        compile_error(f"{SCENE} (point v (top {args}))")

    def test_a_circle_has_a_box(self):
        accepted("(scene s (circle c (r 1))) (point v (bottom-left c 0.1))")
