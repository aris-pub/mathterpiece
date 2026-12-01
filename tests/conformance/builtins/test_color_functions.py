"""Conformance tests of the rule color-functions (docs/spec/builtins.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    MIX,
    NAMES,
    Fraction,
    K,
    accepted,
    compile_error,
    has_type,
    pytest,
    rule,
    value,
)

CHANNEL = st.integers(0, 255)
OPAQUE = st.tuples(CHANNEL, CHANNEL, CHANNEL)
COLOR = st.tuples(CHANNEL, CHANNEL, CHANNEL, CHANNEL)
# Fractions whose binary64 value is exact, so that the exact mix can be worked out.
AMOUNT = st.integers(0, 64).map(lambda n: n / 64)


def up(x: Fraction) -> int:
    """x rounded to a whole number with halves up."""
    return int((x + Fraction(1, 2)) // 1)


def hex_color(c) -> str:
    return "".join(f"{v:02x}" for v in c)


def css_mix(c, d, t: float) -> str:
    """CSS color-mix(in srgb, c, d p%) for p = 100 × t, with premultiplied alpha, worked out
    exactly, and each channel rounded with halves up."""
    t = Fraction(t)
    ca, da = Fraction(c[3], 255), Fraction(d[3], 255)
    alpha = (1 - t) * ca + t * da
    rgb = [((1 - t) * x * ca + t * y * da) / alpha for x, y in zip(c[:3], d[:3], strict=True)]
    return "#" + hex_color([up(v) for v in rgb] + [up(alpha * 255)])


@rule("color-functions")
class TestColorFunctions:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(rgb 1 0 0)", "#ff0000ff"),
            ("(rgb 0 0 1 0)", "#0000ff00"),
            ("(rgb 1 1 1 1)", "#ffffffff"),
        ],
    )
    @NAMES
    def test_rgb(self, expr, expected):
        assert value(f"(color v {expr})", "v") == expected

    @NAMES
    def test_rgb_takes_units(self):
        accepted("(color v (rgb 1 0 0))")
        compile_error("(color v (rgb 2 0 0))")
        compile_error("(color v (rgb 0 0 0 -1))")

    def test_mix_of_two_opaque_colors(self):
        assert value("(color v (mix #'000000' #'ffffff' 0.5))", "v") == "#808080ff"
        assert value("(color v (mix #'ff0000' #'0000ff' 0))", "v") == "#ff0000ff"
        assert value("(color v (mix #'ff0000' #'0000ff' 1))", "v") == "#0000ffff"

    def test_mix_premultiplies_alpha(self):
        assert value("(color v (mix #'ff000080' #'0000ff' 0.5))", "v") == "#5500aac0"
        assert value("(color v (mix #'ff000000' #'0000ffff' 0.5))", "v") == "#0000ff80"

    @MIX
    @examples(300)
    @example((0, 0, 0, 255), (5, 5, 5, 255), 0.5)
    @given(COLOR.filter(lambda c: c[3] > 0), COLOR.filter(lambda c: c[3] > 0), AMOUNT)
    def test_mix_is_css_color_mix(self, c, d, t):
        src = f"(color v (mix #'{hex_color(c)}' #'{hex_color(d)}' {t!r}))"
        assert value(src, "v") == css_mix(c, d, t)

    @pytest.mark.parametrize(
        "src",
        [
            "(color v (mix #'000000' #'ffffff' 2))",
            "(color v (mix #'000000' #'ffffff' -0.5))",
            "(color v (mix 1 #'ffffff' 0.5))",
            "(color v (mix #'000000' 0.5))",
        ],
    )
    def test_mix_takes_two_colors_and_a_unit(self, src):
        compile_error(src)

    @NAMES
    @examples(100)
    @given(OPAQUE, AMOUNT)
    def test_tint_and_shade_mix_with_white_and_black(self, c, t):
        color = f"#'{hex_color(c)}'"
        tint = value(f"(color v (tint {color} {t!r}))", "v")
        shade = value(f"(color v (shade {color} {t!r}))", "v")
        assert tint == value(f"(color v (mix {color} #'ffffff' {t!r}))", "v")
        assert shade == value(f"(color v (mix {color} #'000000' {t!r}))", "v")

    def test_light_dark(self):
        expr = "(light-dark #'000000' #'ffffff')"
        assert value(f"(color v {expr})", "v") == "light-dark(#000000ff, #ffffffff)"
        assert value("(color v (light-dark #'red' #'ff0000'))", "v") == "#ff0000ff"

    @pytest.mark.parametrize(
        "expr",
        [
            "(mix #'000000' #'ffffff' (/ k 3))",
            pytest.param("(tint #'000000' (/ k 3))", marks=NAMES),
            pytest.param("(shade #'000000' (/ k 3))", marks=NAMES),
            "(light-dark #'000000' #'ffffff')",
            pytest.param("(rgb (/ k 3) 0 0)", marks=NAMES),
        ],
    )
    def test_each_evaluates_to_a_color(self, expr):
        has_type(K, expr, "color")
        compile_error(f"{K} (real v {expr})")
