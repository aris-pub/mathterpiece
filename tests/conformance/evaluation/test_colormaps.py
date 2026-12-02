"""Conformance tests of the rule colormaps (docs/spec/evaluation.md)."""

from ._shared import compile_error, pytest, rule, value

HEAT = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'}) "
LAND = "(colormap land {#'000080' #'87ceeb' #'d2b48c'} (positions {-1 0 0})) "


@rule("colormaps")
class TestColormaps:
    @pytest.mark.parametrize("x,color", [(0, "#0000ffff"), (0.5, "#ffffffff"), (1, "#ff0000ff")])
    def test_with_no_positions_the_colors_are_evenly_apart_from_0_to_1(self, x, color):
        assert value(HEAT + f"(color v (heat {x}))", "v") == color

    def test_between_two_positions_the_mix_of_their_colors(self):
        assert value(HEAT + "(color v (heat 0.25))", "v") == value(
            "(color v (mix #'0000ff' #'ffffff' 0.5))", "v"
        )

    @pytest.mark.parametrize("x,color", [(-5, "#0000ffff"), (7, "#ff0000ff")])
    def test_past_the_ends_the_end_colors(self, x, color):
        assert value(HEAT + f"(color v (heat {x}))", "v") == color

    def test_positions(self):
        src = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'} (positions {-1 0 1})) "
        assert value(src + "(color v (heat 0))", "v") == "#ffffffff"

    def test_two_colors_at_one_position_make_an_edge(self):
        assert value(LAND + "(color v (land 0))", "v") == "#d2b48cff"
        assert value(LAND + "(color v (land -1))", "v") == "#000080ff"

    def test_a_colormap_is_a_function_from_a_real_to_a_color(self):
        assert (
            value(HEAT + "(colormap c {#'000000' #'ffffff'}) (color v (c 1))", "v") == "#ffffffff"
        )

    @pytest.mark.parametrize("positions", ["{0 1}", "{0 0.5 1 2}", "{1 0.5 0}", "{0 1 0.5}"])
    def test_positions_of_another_length_or_out_of_order(self, positions):
        compile_error(f"(colormap c {{#'0000ff' #'ffffff' #'ff0000'}} (positions {positions}))")
