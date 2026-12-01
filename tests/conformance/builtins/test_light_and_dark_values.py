"""Conformance tests of the rule light-and-dark-values (docs/spec/builtins.md).

A color whose light value and dark value differ is written "light-dark(#rrggbbaa, #rrggbbaa)" in
the .mtpc (docs/spec/compiled-format.md), and a color whose two values are the same as one
"#rrggbbaa"."""

from ._shared import LERP_COLORS, NAMES, pytest, rule, value

BLACK_WHITE = "(light-dark #'000000' #'ffffff')"
WHITE_BLACK = "(light-dark #'ffffff' #'000000')"


@rule("light-and-dark-values")
class TestLightAndDarkValues:
    def test_mix_mixes_the_light_values_and_the_dark_values_apart(self):
        expr = f"(mix {BLACK_WHITE} {WHITE_BLACK} 0.25)"
        assert value(f"(color v {expr})", "v") == "light-dark(#404040ff, #bfbfbfff)"

    def test_a_color_with_one_value_is_mixed_with_both(self):
        expr = f"(mix {BLACK_WHITE} #'ffffff' 0.5)"
        assert value(f"(color v {expr})", "v") == "light-dark(#808080ff, #ffffffff)"

    @pytest.mark.parametrize(
        "expr, expected",
        [
            pytest.param(
                f"(tint {BLACK_WHITE} 0.5)",
                "light-dark(#808080ff, #ffffffff)",
                marks=NAMES,
            ),
            pytest.param(
                f"(shade {BLACK_WHITE} 0.5)",
                "light-dark(#000000ff, #808080ff)",
                marks=NAMES,
            ),
            pytest.param(
                f"(lerp {BLACK_WHITE} {WHITE_BLACK} 0.25)",
                "light-dark(#404040ff, #bfbfbfff)",
                marks=LERP_COLORS,
            ),
        ],
    )
    def test_the_other_functions_on_colors(self, expr, expected):
        assert value(f"(color v {expr})", "v") == expected

    def test_light_dark_takes_the_light_value_of_one_and_the_dark_value_of_the_other(self):
        expr = "(light-dark (light-dark #'000000' #'111111') (light-dark #'222222' #'333333'))"
        assert value(f"(color v {expr})", "v") == "light-dark(#000000ff, #333333ff)"

    def test_a_mix_whose_two_values_are_the_same_is_one_color(self):
        expr = f"(mix {BLACK_WHITE} {WHITE_BLACK} 0.5)"
        assert value(f"(color v {expr})", "v") == "#808080ff"
