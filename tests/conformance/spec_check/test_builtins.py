import math
from fractions import Fraction

import pytest

from ..live import live
from ..support import compile_error
from ._values import both, drawn, known, lit, number

rule = pytest.mark.rule


def fault(number: int, what: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT values-{number}: {what}")


@rule("string-functions")
class TestFormatOnThePage:
    """fmt with a format spec: the text that Python 3.12 writes, with a number rounded half away
    from 0."""

    @pytest.mark.parametrize(
        "spec, text",
        [
            (".2f", "1.50-2.25j"),
            (".1e", "1.5e+00-2.3e+00j"),
            ("+.0f", "+2-2j"),
            ("", "(1.5-2.25j)"),
            ("*>13", "**(1.5-2.25j)"),
        ],
    )
    def test_a_complex(self, spec, text):
        assert drawn(f"(fmt z '{spec}')", "string", z=("complex", "1.5-2.25i")) == text

    @rule("rounding")
    def test_a_known_complex_is_rounded_away_from_0(self):
        assert known("(fmt z '.0f')", "string", z=("complex", "0.5-2.5i")) == "1-3j"

    @pytest.mark.parametrize("spec", [".3", "10.3", "+.1"])
    @pytest.mark.parametrize("form", ["", "const@"])
    def test_a_precision_with_no_type_is_no_format_of_an_int(self, spec, form):
        # Python: Precision not allowed in integer format specifier.
        compile_error(f"(int n {form}5) (string v f'{{n:{spec}}}')")

    @pytest.mark.parametrize(
        "x, spec, text",
        [
            (2**70, ".0f", "1180591620717411303424"),
            (2**70, ",.1f", "1,180,591,620,717,411,303,424.0"),
            (2**53 + 1, ".2f", "9007199254740993.00"),
            (Fraction(1, 3), ".20f", "0.33333333333333333333"),
            (Fraction(1, 3), ".20e", "3.33333333333333333333e-01"),
            (Fraction(-7, 2), ".0f", "-4"),
            (2**70, ".0%", "118059162071741130342400%"),
        ],
    )
    def test_an_int_or_a_ratio_is_exact(self, x, spec, text):
        assert drawn(f"(fmt x '{spec}')", "string", x=number(x)) == text

    @rule("rounding")
    @pytest.mark.parametrize("x, spec, text", [(65, ".0e", "7e+01"), (25, ".1g", "3e+01")])
    def test_an_int_halfway(self, x, spec, text):
        assert drawn(f"(fmt x '{spec}')", "string", x=number(x)) == text

    @rule("rounding")
    @pytest.mark.parametrize("x", [2**70, Fraction(1, 3), 65, Fraction(1, 8), 1.005, -2.5])
    @pytest.mark.parametrize("places", [0, 2, 20])
    def test_a_known_number_with_f(self, x, places):
        exact = Fraction(repr(x)) if isinstance(x, float) else Fraction(x)
        digits = math.floor(abs(exact) * 10**places + Fraction(1, 2))
        whole, part = divmod(digits, 10**places)
        text = "-" * (x < 0) + str(whole) + (f".{part:0{places}d}" if places else "")
        assert known(f"(fmt x '.{places}f')", "string", x=number(x)) == text

    @pytest.mark.parametrize("x, text", [(0.5, "0.5"), (1234567.0, "1.23457e+06")])
    def test_n_of_a_real(self, x, text):
        assert drawn("(fmt x 'n')", "string", x=number(x)) == text

    def test_a_string_padded_with_0(self):
        assert drawn("(fmt s '05')", "string", s=("string", "'abc'")) == "abc00"

    def test_a_string_cut_after_an_emoji(self):
        assert drawn("(fmt s '.2')", "string", s=("string", "'é😀x'")) == "é😀"

    @pytest.mark.parametrize(
        "x, spec, text",
        [(5, "010,", "00,000,005"), (5, "09_b", "0000_0101"), (5, "<04", "5000")],
    )
    def test_padding_with_0(self, x, spec, text):
        assert known(f"(fmt x '{spec}')", "string", x=number(x)) == text
        assert drawn(f"(fmt x '{spec}')", "string", x=number(x)) == text

    @pytest.mark.parametrize("work_out", [known, drawn])
    def test_padding_with_0_and_places(self, work_out):
        assert work_out("(fmt x '012,.2f')", "string", x=number(5.0)) == "0,000,005.00"

    @pytest.mark.parametrize("work_out", [known, drawn])
    def test_the_alternate_form(self, work_out):
        assert work_out("(fmt x '#.0e')", "string", x=number(5.0)) == "5.e+00"

    def test_a_character_that_is_none(self):
        compile_error("(string v f'{1234567:c}')")

    @rule("same-value-at-both-times")
    @pytest.mark.parametrize(
        "x, spec, text",
        [
            (Fraction(4), ">8", "     4.0"),
            (Fraction(4), "", "4"),
            (Fraction(4), ".3", "4.0"),
            (Fraction(1, 8), "08", "0000.125"),
            (Fraction(1234567), "n", "1.23457e+06"),
            # A real would be 0.5, which has fewer digits.
            (Fraction(10**17 + 1, 2 * 10**17), ".17f", "0.50000000000000001"),
            (Fraction(10**17 + 1, 2 * 10**17), ".18", "0.500000000000000005"),
        ],
    )
    def test_a_ratio_is_formatted_from_its_exact_value_as_a_real(self, x, spec, text):
        given = ("ratio", lit(x))
        assert both(f"(fmt x '{spec}')", "string", x=given) == (text, text)

    def test_the_sign_of_a_number_that_is_rounded_to_0(self):
        assert both("(fmt x '.1f')", "string", x=number(-0.04)) == ("-0.0", "-0.0")

    def test_a_ratio_with_an_empty_spec(self):
        assert both("(fmt x '')", "string", x=number(Fraction(1, 3))) == ("1/3", "1/3")

    def test_none_in_a_list_is_no_type_of_fmt(self):
        compile_error("(string v (fmt {1 none}))")
        compile_error("(string v (fmt {{1 none} {2}}))")

    def test_a_color_in_a_list_is_no_type_of_fmt(self):
        compile_error("(string v (fmt {#'red'}))")


@rule("list-functions", "same-value-at-both-times")
class TestSortedByLargeKeys:
    def test_ints(self):
        xs = ("list[int]", f"{{{2**53 + 1} 5}}")
        assert drawn("(sorted xs (fn x x))", "list[int]", xs=xs) == [5, 2**53 + 1]


@rule("number-functions")
class TestLerpOfLists:
    INTS = "lerp of two lists of ints has the type list[int]"

    def test_the_items_are_reals(self):
        # (lerp A:real B:real T:real) is a real, so no list of ints is the result.
        compile_error("(list[int] v (lerp {0 1} {1 3} 0.5))")

    def test_the_text_of_the_items(self):
        lists = {"a": ("list[int]", "{0 1}"), "b": ("list[int]", "{1 3}")}
        text = drawn("(or? (fmt (lerp a b 0.5)) '')", "string", **lists)
        assert text == "{0.5 2.0}"

    @pytest.mark.parametrize("a, b", [("'a'", "'b'"), ("true", "false"), ("1i", "2i")])
    def test_the_items_are_of_a_type_that_lerp_takes(self, a, b):
        compile_error(f"(list[string|bool|complex|color] v (lerp {{{a}}} {{{b}}} 0.5))")

    def test_lists_of_points_and_of_lists(self):
        points = {"a": ("list[point]", "{[0 1]}"), "b": ("list[point]", "{[1 3]}")}
        assert both("(lerp a b 0.5)", "list[point]|none", **points) == ([[0.5, 2]],) * 2
        lists = {"a": ("list[list[real]]", "{{0 1} {2}}"), "b": ("list[list[real]]", "{{1 3} {4}}")}
        assert (
            both("(lerp a b 0.5)", "list[list[real]|none]|none", **lists) == ([[0.5, 2], [3]],) * 2
        )


@rule("number-functions")
class TestLerpOfColors:
    @pytest.mark.parametrize("t, color", [("-1", "#ff000000"), ("2", "#00ff0000")])
    def test_outside_0_to_1_it_is_one_of_the_two(self, t, color):
        colors = {"a": ("color", "#'ff000000'"), "b": ("color", "#'00ff0000'")}
        assert both("(lerp a b t)", "color", t=("real", t), **colors) == (color, color)


@rule("color-functions", "color-channel-values", "correctly-rounded-reals")
class TestMixedChannels:
    @pytest.mark.parametrize(
        "c, d, t",
        [
            ((255, 0, 0, 255), (0, 0, 255, 128), 0.25),
            ((12, 200, 7, 51), (250, 3, 99, 204), 0.1),
            ((255, 128, 0, 0), (0, 0, 255, 255), 0.5),
            ((255, 128, 0, 0), (9, 8, 7, 0), 0.5),
        ],
    )
    def test_the_channels_are_mixed_with_premultiplied_alpha(self, c, d, t):
        a, b = ([Fraction(v / 255) for v in color] for color in (c, d))
        part = Fraction(t)
        alpha = a[3] * (1 - part) + b[3] * part
        mixed = [
            (a[i] * a[3] * (1 - part) + b[i] * b[3] * part) / (alpha or 1) for i in range(3)
        ] + [alpha]
        colors = {
            name: ("color", "#'" + "".join(f"{v:02x}" for v in color) + "'")
            for name, color in (("c", c), ("d", d))
        }
        for channel, value in zip("rgba", mixed, strict=True):
            read = f"(let ((m (mix c d t))) m.{channel})"
            assert both(read, "real", t=("unit", repr(t)), **colors) == (float(value),) * 2


@rule("signature-letters", "list-building")
class TestTheNarrowestTypeOfTheItems:
    """The type of k is (real (>= 1) (<= 3)), so T is that type, and so is the type of an item."""

    @pytest.mark.parametrize(
        "expr", ["(joined {k 1} {k 2})", "(flattened {{k 1} {k 2}})", "(repeated k 3)"]
    )
    def test_the_conditions_of_the_items_are_kept(self, expr):
        page = live(f"(real k 2 (>= 1) (<= 3)) (list[(real (>= 1) (<= 3))] v {expr})")
        assert page["v"][0] == 2

    @pytest.mark.parametrize(
        "expr", ["(reversed xs)", "(where xs (fn x true))", "(joined xs xs)", "(repeated xs[0] 1)"]
    )
    def test_the_choices_of_the_items_are_kept(self, expr):
        page = live(
            "(type side string (one-of 'l' 'r')) (list[side] xs {'l' 'r'} (length 2))"
            f"(list[side] v {expr})"
        )
        assert set(page["v"]) <= {"l", "r"}


BOX = {
    "top": (1, 3.5),
    "bottom": (1, 0.5),
    "left": (-1.5, 2),
    "right": (3.5, 2),
    "top-left": (-1.5, 3.5),
    "top-right": (3.5, 3.5),
    "bottom-left": (-1.5, 0.5),
    "bottom-right": (3.5, 0.5),
}


@rule("box-points")
class TestPointsOnABox:
    @pytest.mark.parametrize("side, at", BOX.items())
    def test_each_side_moved_out_by_a_gap(self, side, at):
        # The box is from [-1 1] to [3 3]. The stroke does not count.
        rect = "(rect p (pos [1 2]) (width 4) (height 2) (stroke #'red') (stroke-width 9))"
        page = live(f"(scene s {rect}) (real gap 0.5) (point v ({side} p gap))")
        assert page["v"] == list(at)

    @pytest.mark.parametrize(
        "shape, call, at",
        [
            ("(circle p (r 1) (scale-x 3) (shift [1 1]))", "(top-right p 1)", [5, 3]),
            ("(polygon p (points {[0 0] [2 0] [0 1]}) (rotate 90))", "(bottom-left p)", [-1, 0]),
            ("(line p (from [3 1]) (to [-1 4]))", "(bottom-right p 1)", [4, 0]),
            ("(arc p (from 0) (to 90))", "(top-right p)", [1, 1]),
            ("(bezier p (to [2 0]) (controls {[1 2]}))", "(top p)", [1, 1]),
            ("(group p (shift [1 1]) (circle a) (circle b (x 3) (r 2)))", "(top p 1)", [3, 4]),
        ],
    )
    def test_the_box_is_around_the_shape_after_its_frame(self, shape, call, at):
        assert live(f"(scene s {shape}) (point v {call})")["v"] == at

    def test_the_point_is_converted_as_a_read(self):
        rect = "(rect p (pos [1 2]) (width 4) (height 2))"
        turned = f"(scene s (group g (rotate 90) {rect})) (point v (top g.p 0.5))"
        assert live(turned)["v"] == [-3.5, 1]
        inside = f"(scene s {rect} (group g (shift [10 20]) (circle c (pos (top p 0.5)))))"
        assert live(inside).values("c.x", "c.y") == [-9, -16.5]

    @rule("correctly-rounded-reals")
    @fault(38, "a point on a box is rounded more than once")
    def test_the_result_is_rounded_once(self):
        # Exactly 0.1 + 0.7 / 2 + 0.1, whose nearest binary64 number is 0.55.
        page = live("(scene s (rect p (pos [0 0.1]) (height 0.7))) (point v (top p 0.1))")
        assert page["v"][1] == 0.55


@rule("list-building", "list-reading", "min-and-max", "same-value-at-both-times")
class TestListsOnThePage:
    XS = ("list[int]", "{5 6 7 8}")

    @pytest.mark.parametrize(
        "a, b, items",
        [
            (1, 3, [6, 7]),
            (-2, 4, [7, 8]),
            (-9, -1, [5, 6, 7]),
            (3, 1, []),
            (-1, 99, [8]),
            (7, 9, []),
            (2**60, 2**61, []),
        ],
    )
    def test_slice(self, a, b, items):
        given = {"xs": self.XS, "a": number(a), "b": number(b)}
        assert both("(slice xs a b)", "list[int]", **given) == (items, items)

    @pytest.mark.parametrize(
        "expr, result, xs, value",
        [
            ("(distinct xs)", "list[real]", ("list[real]", "{1 2 0 -0.0 1 2}"), [1, 2, 0]),
            ("(distinct xs (key (fn x (mod x 3))))", "list[int]", XS, [5, 6, 7]),
            ("(sorted xs (fn x (mod x 2)))", "list[int]", XS, [6, 8, 5, 7]),
            ("(min xs (key (fn x (mod x 2))))", "int|none", XS, 6),
            ("(max xs (key (fn x (mod x 2))))", "int|none", XS, 5),
            ("(max xs 7.5)", "real", XS, 8),
            ("(reduce xs 10 (fn (a b) (- a b)))", "int", XS, -16),
            ("(any xs)", "bool", ("list[bool]", "{}"), False),
            ("(all xs)", "bool", ("list[bool]", "{}"), True),
            ("(sum xs)", "real", ("list[real]", "{1e150 1e150 -1e150}"), 1e150),
            ("(sum xs)", "real", ("list[real]", "{0.1 0.1 0.1 0.1 0.1 0.1 0.1 0.1 0.1 0.1}"), 1),
        ],
    )
    def test_the_other_functions(self, expr, result, xs, value):
        assert both(expr, result, xs=xs) == (value, value)


@rule("steps-ease")
class TestStepsOnThePage:
    @pytest.mark.parametrize("n, p", [(1, 0.5), (3, 0), (3, 1), (10, 0.1), (7, 0.5)])
    @pytest.mark.parametrize("t", [0.0, 0.05, 0.1, 0.5, 0.7, 1.0])
    def test_the_times_at_or_before_t(self, n, p, t):
        jumps = sum((i + Fraction(p)) / n <= Fraction(t) for i in range(n))
        expr = f"((steps {n} (at {p})) t)"
        assert both(expr, "real", t=("unit", repr(t))) == (float(Fraction(jumps, n)),) * 2


@rule("angle-functions", "correctly-rounded-reals")
class TestAnglesInDegrees:
    @pytest.mark.parametrize(
        "f, x, value",
        [
            ("sind", 30, 0.5),
            ("sind", -330, 0.5),
            ("cosd", 60, 0.5),
            ("cosd", 90, 0),
            ("tand", 45, 1),
            ("tand", 135, -1),
            ("secd", 60, 2),
            ("cscd", 210, -2),
            ("cotd", 225, 1),
            ("sind", 360 * 10**15, 0),
        ],
    )
    def test_exact_values(self, f, x, value):
        assert both(f"({f} x)", "real|none", x=("real", str(x))) == (value, value)

    @pytest.mark.parametrize(
        "f, x, value",
        [("acot", -1, 0.75 * math.pi), ("asec", -1, math.pi), ("acsc", -1, -math.pi / 2)],
    )
    def test_the_branch_of_the_inverses(self, f, x, value):
        assert both(f"({f} x)", "real|none", x=("real", str(x))) == (value, value)
