import math

import pytest

from ..live import live
from ._values import both, drawn, number

rule = pytest.mark.rule


@rule("math-file")
class TestMath:
    @pytest.mark.parametrize(
        "a, b",
        [(0, 0), (0, 5), (-12, 18), (12, -18), (-7, 0), (10**150, 6 * 10**149), (10**150 - 1, 3)],
    )
    def test_gcd(self, a, b):
        given = {"a": number(a), "b": number(b)}
        assert both("(gcd a b)", "int", "(import math gcd)", **given) == (math.gcd(a, b),) * 2

    @pytest.mark.parametrize("n", [0, 1, 20, 95, 97, 200, 10**6])
    def test_factorial_is_exact_up_to_the_number_limit(self, n):
        value = min(math.factorial(min(n, 200)), 10**150)
        page = live(f"(import math factorial) (int n {n} (>= 0)) (int v (factorial n))")
        assert page["v"] == value

    @pytest.mark.parametrize("n, k", [(5, 0), (5, 5), (5, 6), (0, 0), (90, 45), (96, 3)])
    def test_binomial(self, n, k):
        src = f"(import math binomial) (int n {n} (>= 0)) (int k {k} (>= 0)) (int v (binomial n k))"
        assert live(src)["v"] == math.comb(n, k)

    @pytest.mark.parametrize(
        "expr, value",
        [
            ("(clamped 5 lo hi)", 0),
            ("(smoothstep 0 4 1)", 0.15625),
            ("(smoothstep 4 0 1)", 0.84375),
            ("(smoothstep lo lo 1)", None),
            ("(rescaled 5 0 10 20 30)", 25),
            ("(rescaled 5 hi hi 20 30)", None),
            ("(mean xs)", None),
        ],
    )
    def test_the_other_functions_on_the_page(self, expr, value):
        name = expr[1:].split()[0]
        given = {"lo": ("real", "3"), "hi": ("real", "0"), "xs": ("list[real]", "{}")}
        assert drawn(expr, "real|none", f"(import math {name})", **given) == value


@rule("strings-file")
class TestDigits:
    @pytest.mark.parametrize("n", [0, 7, 10, -5, -120, 10**150 - 1])
    @pytest.mark.parametrize(
        "f, digits", [("subscript", "₋₀₁₂₃₄₅₆₇₈₉"), ("superscript", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")]
    )
    def test_each_digit_and_the_sign(self, f, digits, n):
        text = str(n).translate(str.maketrans("-0123456789", digits))
        assert both(f"({f} n)", "string", f"(import strings {f})", n=number(n)) == (text, text)


@rule("animations-file")
class TestAnimations:
    SCENE = "(scene s (circle c (opacity 0.6) (drawn 0.3)))"

    def after(self, animation: str, attribute: str, *times: float) -> list:
        name = animation.split()[0]
        page = live(f"(import animations {name}) {self.SCENE} (button b ({animation}))")
        page.press("b")
        seen = []
        for seconds in times:
            page.wait(seconds)
            seen.append(page[f"c.{attribute}"])
        return seen

    def test_a_fade_in_starts_at_0(self):
        assert self.after("fade-in c", "opacity", 0, 0.5) == [0, 1]

    def test_a_fade_out_starts_where_the_opacity_is(self):
        assert self.after("fade-out c", "opacity", 0, 0.5) == [0.6, 0]

    def test_the_outline_is_drawn_from_its_start(self):
        assert self.after("draw-on c 0.2", "drawn", 0, 0.3) == [0, 1]

    def test_a_pulse_grows_and_goes_back(self):
        start, top, end = self.after("pulse c 2 1", "scale-x", 0, 0.5, 0.6)
        assert (start, end) == (1, 1)
        assert top == pytest.approx(2, abs=0.15)
