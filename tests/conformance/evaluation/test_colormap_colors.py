"""Conformance tests of the rule colormap-colors (docs/spec/evaluation.md)."""

from ._shared import pytest, rule, value

HEAT = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'}) "
LAND = "(colormap land {#'000080' #'87ceeb' #'d2b48c'} (positions {-1 0 0})) "
EDGE_FIRST = "(colormap heat {#'0000ff' #'ffffff' #'ff0000'} (positions {0 0 1})) "
EDGE_INSIDE = "(colormap c {#'0000ff' #'ffffff' #'ff0000' #'000000'} (positions {0 0.5 0.5 1})) "


@rule("colormap-colors")
class TestColormapColors:
    def test_between_two_positions_the_mix_of_their_colors(self):
        assert value(HEAT + "(color v (heat 0.25))", "v") == value(
            "(color v (mix #'0000ff' #'ffffff' 0.5))", "v"
        )

    @pytest.mark.parametrize("x,color", [(-5, "#0000ffff"), (7, "#ff0000ff")])
    def test_past_the_ends_the_end_colors(self, x, color):
        assert value(HEAT + f"(color v (heat {x}))", "v") == color

    def test_two_colors_at_one_position_make_an_edge(self):
        assert value(LAND + "(color v (land 0))", "v") == "#d2b48cff"
        assert value(LAND + "(color v (land -1))", "v") == "#000080ff"

    def test_an_edge_at_the_first_position(self):
        assert value(EDGE_FIRST + "(color v (heat 0))", "v") == "#0000ffff"
        assert value(EDGE_FIRST + "(color v (heat 0.5))", "v") == value(
            "(color v (mix #'ffffff' #'ff0000' 0.5))", "v"
        )

    def test_an_edge_between_the_ends(self):
        assert value(EDGE_INSIDE + "(color v (c 0.5))", "v") == "#ff0000ff"
