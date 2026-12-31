"""Conformance tests of the rule equality-by-content (docs/spec/evaluation.md)."""

import math

from hypothesis import assume, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import INVERSE, Fraction, pytest, rule, value

VALUES = st.one_of(
    st.integers(-(10**20), 10**20).map(Fraction),
    st.fractions(max_denominator=12),
    st.floats(-1e20, 1e20).map(Fraction),
    st.sampled_from([0, 1, -1]).map(Fraction),
)


def literals(v: Fraction) -> list[str]:
    """Each literal that is exactly the number v: an int, a ratio, a real and a complex."""
    texts = [f"{v.numerator}/{v.denominator}"]
    if v.denominator == 1:
        texts.append(str(v.numerator))
    if Fraction(float(v)) == v:
        texts += [repr(float(v)), f"{float(v)!r}+0i"]
    if v == 0:
        texts.append("-0.0")
    return texts


def number(v: Fraction):
    return st.sampled_from(literals(v))


# The characters that a string literal holds as they are, and the three escapes.
CHARACTERS = st.one_of(
    st.characters(min_codepoint=0x20, max_codepoint=0x7E, exclude_characters="'\\"),
    st.sampled_from(["\\'", "\\\\", "\\n"]),
)
STRINGS = st.lists(CHARACTERS, max_size=4).map("".join)


@rule("equality-by-content")
class TestEqualityByContent:
    @pytest.mark.parametrize(
        "a, b, result",
        [
            ("0", "-0.0", True),
            ("1", "1.0", True),
            ("1/2", "0.5", True),
            ("1+0i", "1.0", True),
            ("1+2i", "1+2i", True),
            ("(+ 0.1 0.2)", "0.3", False),
            ("'a'", "'a'", True),
            ("'a'", "'A'", False),
            ("true", "true", True),
            ("{1 2}", "{1 2}", True),
            ("{1 2}", "{1 2 3}", False),
            ("(as point [1 2])", "(as point [1 2])", True),
            ("(as color #'navy')", "(as color #'#000080')", True),
        ],
    )
    def test_values_compare_by_content(self, a, b, result):
        assert value(f"(bool v (= {a} {b}))", "v") is result
        assert value(f"(bool v (!= {a} {b}))", "v") is (not result)

    # An int or a ratio equals the real nearest to it, which the test after this one checks, so two
    # numbers that differ only that way are left out here.
    @examples(300)
    @given(st.data(), VALUES, VALUES)
    def test_numbers_are_equal_when_they_are_the_same_number(self, data, a, b):
        if data.draw(st.booleans()):
            b = a
        assume(a == b or float(a) != float(b))
        x, y = data.draw(number(a)), data.draw(number(b))
        equal = a == b
        assert value(f"(bool v (= {x} {y}))", "v") is equal
        assert value(f"(bool v (!= {x} {y}))", "v") is (not equal)

    @examples(300)
    @given(st.fractions(max_denominator=50) | st.integers(-(10**20), 10**20), st.integers(-2, 2))
    def test_an_int_or_a_ratio_equals_the_real_nearest_to_it(self, a, steps):
        near = real = float(a)
        for _ in range(abs(steps)):
            real = math.nextafter(real, math.copysign(math.inf, steps))
        exact = f"{a.numerator}/{a.denominator}" if isinstance(a, Fraction) else str(a)
        assert value(f"(bool v (= {exact} {real!r}))", "v") is (real == near)
        assert value(f"(bool v (= {real!r} {exact}))", "v") is (real == near)

    @examples(300)
    @given(st.lists(st.integers(-3, 3), max_size=4), st.lists(st.integers(-3, 3), max_size=4))
    def test_lists_are_equal_when_their_items_are(self, a, b):
        xs, ys = (f"(as list[int] {{{' '.join(map(str, items))}}})" for items in (a, b))
        assert value(f"(bool v (= {xs} {ys}))", "v") is (a == b)

    @examples(300)
    @given(STRINGS, STRINGS)
    def test_strings_are_equal_when_they_are_exactly_the_same(self, a, b):
        assert value(f"(bool v (= '{a}' '{b}'))", "v") is (a == b)

    def test_none_equals_only_none(self):
        assert value(INVERSE + "(bool v (= (f 0) (f 0)))", "v") is True
        assert value(INVERSE + "(bool v (= (f 0) 1))", "v") is False

    @pytest.mark.parametrize(
        "src, result",
        [
            ("(bool v (= g g))", True),
            ("(bool v (!= g g))", False),
            ("(bool v (= g h))", False),
            ("(bool v (= {g h} {g h}))", True),
            ("(bool v (let ((f g)) (= f g)))", True),
            ("(bool v (let ((f (fn ((real x)) x))) (= f f)))", True),
            ("(bool v (= (fn ((real x)) x) (fn ((real x)) x)))", False),
        ],
    )
    def test_functions_are_equal_when_they_are_the_same_object(self, src, result):
        funcs = "(func[real] g ((real x)) x) (func[real] h ((real x)) x) "
        assert value(funcs + src, "v") is result

    COLORS = (
        "(string|color a const@'#ff0000ff') (string|color b const@#'red') "
        "(list[string|color] xs const@{'#ff0000ff' #'red' 'red' #'#f00'}) "
    )

    @pytest.mark.parametrize(
        "src, result",
        [
            ("(bool v (= a b))", False),
            ("(bool v (!= a b))", True),
            ("(bool v (= a '#ff0000ff'))", True),
            ("(bool v (= b #'#f00'))", True),
            ("(bool v (= (as string|color '#ff0000ff') (as string|color #'red')))", False),
            ("(bool v (= (as list[string|color] {a}) (as list[string|color] {b})))", False),
            ("(bool v (let ((c a) (d b)) (= c d)))", False),
            ("(int v (if (= a b) 1 2))", 2),
            ("(bool v (has? (as list[string|color] {a}) b))", False),
            ("(bool v (has? (as list[string|color] {b}) a))", False),
            ("(bool v (= xs[0] xs[1]))", False),
            ("(int|none v (index xs b))", 1),
            ("(int|none v (index xs 'red'))", 2),
            ("(int v (. (distinct xs) 'length'))", 3),
            ("(int v (count xs (fn x (= x b))))", 2),
            ("(int v (. (where xs (fn x (!= x b))) 'length'))", 2),
            ("(func f ((string|color c) (string|color d)) (= c d)) (bool v (f a b))", False),
            # A call with a string and a call with the color of that text are two calls.
            ("(func f ((string|color c)) (= c a)) (list[bool] v {(f a) (f b)})", [True, False]),
        ],
    )
    def test_a_string_never_equals_a_color(self, src, result):
        assert value(self.COLORS + src, "v") == result

    @pytest.mark.parametrize("color", ["(tint #'red' 0)", "(mix #'red' #'blue' 0)", "(rgb 1 0 0)"])
    def test_a_computed_color_equals_a_color_and_no_string(self, color):
        assert value(self.COLORS + f"(bool v (= {color} b))", "v") is True
        assert value(self.COLORS + f"(bool v (= {color} a))", "v") is False

    def test_the_light_value_of_a_color_is_a_color(self):
        src = "(string|color a const@(light-dark #'red' #'red')) (string|color b const@#'red') "
        assert value(src + "(bool v (= a b))", "v") is True
        src = "(color c const@(light-dark (light-dark #'red' #'blue') #'red')) "
        assert value(src + "(bool v (= (as string|color c) (as string|color #'red')))", "v") is True
