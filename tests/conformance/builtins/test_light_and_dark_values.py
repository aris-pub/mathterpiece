"""Conformance tests of the rule light-and-dark-values (docs/spec/builtins.md).

The compiler holds a color whose light value L and dark value D differ as "light-dark(L, D)", and a
color whose two values are the same as that one value."""

from mathterpiece.colors import from_channels
from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ._shared import accepted, pytest, rule, value

BLACK_WHITE = "(light-dark #'000000' #'ffffff')"
WHITE_BLACK = "(light-dark #'ffffff' #'000000')"


def gray(x: float) -> str:
    return from_channels([x, x, x, 1])


def both(light: str, dark: str) -> str:
    return f"light-dark({light}, {dark})"


@rule("light-and-dark-values")
class TestLightAndDarkValues:
    def test_mix_mixes_the_light_values_and_the_dark_values_apart(self):
        expr = f"(mix {BLACK_WHITE} {WHITE_BLACK} 0.25)"
        assert value(f"(color v {expr})", "v") == both(gray(0.25), gray(0.75))

    def test_a_color_with_one_value_is_mixed_with_both(self):
        expr = f"(mix {BLACK_WHITE} #'ffffff' 0.5)"
        assert value(f"(color v {expr})", "v") == both(gray(0.5), gray(1))

    @pytest.mark.parametrize(
        "expr, expected",
        [
            (f"(tint {BLACK_WHITE} 0.5)", both(gray(0.5), gray(1))),
            (f"(shade {BLACK_WHITE} 0.5)", both(gray(0), gray(0.5))),
            (f"(lerp {BLACK_WHITE} {WHITE_BLACK} 0.25)", both(gray(0.25), gray(0.75))),
        ],
    )
    def test_the_other_functions_on_colors(self, expr, expected):
        assert value(f"(color v {expr})", "v") == expected

    def test_light_dark_takes_the_light_value_of_one_and_the_dark_value_of_the_other(self):
        expr = "(light-dark (light-dark #'000000' #'111111') (light-dark #'222222' #'333333'))"
        assert value(f"(color v {expr})", "v") == "light-dark(#000000ff, #333333ff)"

    def test_a_mix_whose_two_values_are_the_same_is_one_color(self):
        expr = f"(mix {BLACK_WHITE} {WHITE_BLACK} 0.5)"
        assert value(f"(color v {expr})", "v") == gray(0.5)


RED_BLUE = "(light-dark #'red' #'blue')"


def channel_error(src: str, channel: str) -> None:
    """The prove step rejects the source, with an error that names the channel."""
    with pytest.raises(CompileError, match=rf"'{channel}'.*differ.*light.*dark") as e:
        prove_forms(parse(src))
    assert "color-channels" in e.value.rules


@rule("color-channels")
class TestChannelsOfALightDarkColor:
    def test_a_channel_whose_light_and_dark_values_differ_is_a_compile_error(self):
        channel_error(f"(color k const@{RED_BLUE}) (real v const@k.r)", "r")

    def test_a_channel_whose_light_and_dark_values_are_the_same_is_that_number(self):
        src = "(color k const@(light-dark #'ff0000' #'ff00ff')) (real v const@k.r)"
        assert value(src, "v") == 1

    def test_each_channel_is_checked_apart(self):
        decl = "(color k const@(light-dark #'ff0000' #'ff00ff'))"
        assert value(f"{decl} (real v k.g)", "v") == 0
        assert value(f"{decl} (real v k.a)", "v") == 1
        channel_error(f"{decl} (real v k.b)", "b")

    def test_a_color_that_is_known_when_compiling_without_const(self):
        channel_error("(color c const@#'red') (color k (light-dark c #'blue')) (real v k.r)", "r")

    def test_a_channel_of_an_expression(self):
        channel_error(f"(real v (. {RED_BLUE} 'b'))", "b")

    def test_a_mix_whose_two_values_are_the_same_has_channels(self):
        src = f"(color k const@(mix {BLACK_WHITE} {WHITE_BLACK} 0.5)) (real v k.r)"
        assert value(src, "v") == 0.5

    def test_a_copy_of_a_foreach(self):
        src = (
            f"(list[color] cs const@{{#'red' {RED_BLUE}}}) (foreach i 2 (real @'v-{{i}}' cs[i].r))"
        )
        channel_error(src, "r")

    def test_a_foreach_whose_copies_all_have_one_red(self):
        src = (
            "(list[color] cs const@{#'red' (light-dark #'ff0000' #'ff00ff')}) "
            "(foreach i 2 (real @'v-{i}' cs[i].r))"
        )
        accepted(src)
