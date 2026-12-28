"""Conformance tests of the rule colormaps (docs/spec/evaluation.md)."""

from ._shared import accepted, compile_error, pytest, rule, value

HEAT = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'}) "
LAND = "(colormap land {#'000080' #'87ceeb' #'d2b48c'} (positions {-1 0 0})) "


@rule("colormaps")
class TestColormaps:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.122: the compiler stops with an IndexError")
    def test_a_colormap_with_no_colors(self):
        compile_error("(colormap c {})")

    def test_positions_that_are_not_known_when_compiling(self):
        compile_error("(list[real] ps {0 1}) (colormap c {#'0000ff' #'ff0000'} (positions ps))")

    def test_a_single_color(self):
        assert value("(colormap c {#'0000ff'}) (color v (c 0.5))", "v") == "#0000ffff"

    @pytest.mark.parametrize("x,color", [(0, "#0000ffff"), (0.5, "#ffffffff"), (1, "#ff0000ff")])
    def test_with_no_positions_the_colors_are_evenly_apart_from_0_to_1(self, x, color):
        assert value(HEAT + f"(color v (heat {x}))", "v") == color

    def test_positions(self):
        src = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'} (positions {-1 0 1})) "
        assert value(src + "(color v (heat 0))", "v") == "#ffffffff"

    def test_a_colormap_is_a_function_from_a_real_to_a_color(self):
        assert (
            value(HEAT + "(colormap c {#'000000' #'ffffff'}) (color v (c 1))", "v") == "#ffffffff"
        )

    @pytest.mark.parametrize("positions", ["{0 1}", "{0 0.5 1 2}", "{1 0.5 0}", "{0 1 0.5}"])
    def test_positions_of_another_length_or_out_of_order(self, positions):
        compile_error(f"(colormap c {{#'0000ff' #'ffffff' #'ff0000'}} (positions {positions}))")


@rule("colormaps")
class TestColorsWithAKnownLength:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.132: the compiler accepts it")
    def test_colors_whose_length_is_not_known(self):
        compile_error("(list[color] cs {#'blue' #'red'}) (colormap heat cs)")

    def test_colors_with_a_length_in_their_type(self):
        accepted("(list[color] cs {#'blue' #'red'} (length 2)) (colormap heat cs)")
