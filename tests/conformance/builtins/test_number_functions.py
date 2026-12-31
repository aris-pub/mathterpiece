"""Conformance tests of the rule number-functions (docs/spec/builtins.md)."""

import math
from decimal import ROUND_HALF_UP, Decimal

from hypothesis import example, given
from hypothesis import strategies as st

from mathterpiece.colors import from_channels

from ..live import live
from ..support import examples
from ._shared import (
    Fraction,
    K,
    accepted,
    compile_error,
    has_type,
    kind,
    pytest,
    range_is,
    rule,
    value,
)

REALS = st.floats(-1e6, 1e6)


def half_up(x: float, places: int = 0) -> Decimal:
    """x rounded by the rule rounding: from its shortest decimal, halves away from 0."""
    return Decimal(repr(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def real(name: str, lo, hi) -> str:
    return f"(real {name} {lo} (>= {lo}) (<= {hi}))"


@rule("number-functions")
class TestAbs:
    @pytest.mark.parametrize(
        "expr, expected, t",
        [
            ("(abs -3)", 3, "int"),
            ("(abs -1/3)", Fraction(1, 3), "ratio"),
            ("(abs -2.5)", 2.5, "real"),
            ("(abs 3+4i)", 5.0, "real"),
        ],
    )
    def test_its_value_and_its_type(self, expr, expected, t):
        assert value(f"({t} v {expr})", "v") == expected
        assert kind(expr) == t

    def test_abs_of_an_int_is_an_int(self):
        has_type("(int n 2)", "(abs n)", "int")
        compile_error(f"{K} (int v (abs k))")

    @pytest.mark.parametrize(
        "decls, lo, hi",
        [
            (real("k", -2, 1), 0, 2),
            (real("k", 1, 3), 1, 3),
            (real("k", -3, -1), 1, 3),
            ("(real k 1)", 0, None),
        ],
    )
    def test_its_range(self, decls, lo, hi):
        range_is(decls, "(abs k)", lo, hi)


@rule("number-functions")
class TestSqrtExpLog:
    def test_values(self):
        assert value("(real v (sqrt 4))", "v") == 2.0
        assert value("(real v (exp 0))", "v") == 1.0
        assert value("(real v (log euler))", "v") == 1.0
        assert value("(real v (log 8 2))", "v") == 3.0
        assert value("(real v (log 100 10))", "v") == 2.0

    @pytest.mark.parametrize("expr", ["(sqrt 4)", "(exp 0)", "(log 8 2)", "(log 1)"])
    def test_each_evaluates_to_a_real(self, expr):
        assert kind(expr) == "real"

    @examples(200)
    @given(st.floats(0, 1e50))
    def test_sqrt_of_every_real_at_least_0(self, x):
        assert value(f"(real v (sqrt {x!r}))", "v") == math.sqrt(x)

    @pytest.mark.parametrize(
        "decls, lo, hi",
        [
            (real("j", 1, 9), 1.0, 3.0),
            (real("j", -3, 4), 0.0, 2.0),
            (real("j", -3, -1), 0.0, 0.0),
        ],
    )
    def test_the_range_of_sqrt(self, decls, lo, hi):
        range_is(decls, "(sqrt j)", lo, hi)

    def test_the_range_of_exp(self):
        range_is(real("j", 0, 1), "(exp j)", 1.0, math.e)
        range_is(real("j", -1, 0), "(exp j)", 1 / math.e, 1.0)

    @pytest.mark.parametrize(
        "decls, expr, lo, hi",
        [
            (real("j", 1, 4), "(log j)", 0.0, math.log(4)),
            (real("j", 1, 4), "(log j 2)", 0.0, 2.0),
            (real("j", 2, 4), "(log 16 j)", 2.0, 4.0),
            (real("j", 1, 4) + " " + real("b", 0.25, 0.5), "(log j b)", -2.0, 0.0),
            (real("j", 0, 4), "(log j)", None, None),
            (real("j", 1, 4) + " " + real("b", 0.5, 2), "(log j b)", None, None),
        ],
    )
    def test_the_range_of_log(self, decls, expr, lo, hi):
        range_is(decls, expr, lo, hi)


@rule("number-functions")
class TestSignAndRounding:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(sign -3.5)", -1),
            ("(sign 0)", 0),
            ("(sign 0.25)", 1),
            ("(round 2.5)", 3),
            ("(round -2.5)", -3),
            ("(round 2.4)", 2),
            ("(floor -2.5)", -3),
            ("(floor 2)", 2),
            ("(ceil -2.5)", -2),
            ("(ceil 2.1)", 3),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(int v {expr})", "v") == expected

    @pytest.mark.parametrize("f", ["sign", "round", "floor", "ceil"])
    def test_each_evaluates_to_an_int(self, f):
        has_type(K, f"({f} k)", "int")
        assert kind(f"({f} 2.5)") == "int"

    @examples(300)
    @example(0.5)
    @example(-0.5)
    @given(REALS)
    def test_round_floor_and_ceil_of_every_real(self, x):
        assert value(f"(int v (round {x!r}))", "v") == int(half_up(x))
        assert value(f"(int v (floor {x!r}))", "v") == math.floor(x)
        assert value(f"(int v (ceil {x!r}))", "v") == math.ceil(x)

    @pytest.mark.parametrize(
        "decls, expr, lo, hi",
        [
            (real("k", 0, 3), "(sign (- k 1))", -1, 1),
            (real("k", 1, 3), "(sign k)", 1, 1),
            (real("k", 0, 3), "(floor (* 1.5 k))", 0, 4),
            (real("k", 0.5, 2.5), "(round k)", 1, 3),
            (real("k", -1.5, 2.5), "(ceil k)", -1, 3),
            (real("k", -1.5, 2.5), "(floor k)", -2, 2),
        ],
    )
    def test_the_range_is_the_ends_each_rounded(self, decls, expr, lo, hi):
        range_is(decls, expr, lo, hi, "int")

    def test_round_takes_one_argument(self):
        compile_error("(real v (round 2.567 2))")


@rule("number-functions")
class TestPlaces:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(places 2.675 2)", 2.68),
            ("(places 1234 -2)", 1200.0),
            ("(places 1250 -2)", 1300.0),
            ("(places -2.5 0)", -3.0),
            ("(places 0.125 2)", 0.13),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    def test_it_evaluates_to_a_real(self):
        assert kind("(places 2 1)") == "real"
        compile_error(f"{K} (int v (places k 0))")

    @examples(200)
    @given(REALS, st.integers(-5, 8))
    def test_places_of_every_real(self, x, k):
        assert value(f"(real v (places {x!r} {k}))", "v") == float(half_up(x, k))

    def test_its_range(self):
        decls = real("k", 0.123, 0.987)
        range_is(decls, "(places k 1)", 0.1, 1.0)
        range_is(f"{decls} (int j 0 (>= 0) (<= 1))", "(places k j)", 0.0, 1.0)
        range_is(f"{decls} (int j 0 (>= 0) (<= 20))", "(places k j)", 0.0, 1.0)
        range_is(f"{decls} (int j 0 (>= 0) (<= 21))", "(places k j)", None, None)


@rule("number-functions")
class TestUnwrap:
    def test_its_value(self):
        assert value("((modular real 0 360) h const@400) (real v (unwrap h))", "v") == 40

    def test_its_type_is_the_type_of_the_modular_type(self):
        has_type("((modular int 0 12) h 5)", "(unwrap h)", "int")

    def test_its_range(self):
        range_is("((modular real 0 360) h 10)", "(unwrap h)", 0, 360)

    def test_it_takes_only_a_modular_value(self):
        accepted("((modular real 0 360) h 10) (real v (unwrap h))")
        compile_error("(real v (unwrap 3))")


@rule("number-functions")
class TestLerp:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(lerp 1 3 0.5)", 2.0),
            ("(lerp 0 10 0)", 0.0),
            ("(lerp 0 10 1)", 10.0),
        ],
    )
    def test_numbers(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "expr, expected", [("(lerp 0 10 1.1)", 11.0), ("(lerp 0 10 -1)", -10.0)]
    )
    def test_numbers_past_the_ends(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    def test_points(self):
        assert value("(point v (lerp [0 0] [10 20] 0.5))", "v") == (5, 10)

    def test_points_past_the_ends(self):
        assert value("(point v (lerp [0 0] [10 20] 3))", "v") == (30, 60)

    def test_colors(self):
        half = value("(color v (lerp #'000000' #'ffffff' 0.5))", "v")
        assert half == from_channels([0.5, 0.5, 0.5, 1])
        assert value("(color v (lerp #'000000' #'ffffff' 2))", "v") == "#ffffffff"

    def test_a_color_that_is_none_gives_none(self):
        consts = "(color|none a const@none) (color|none b const@none) "
        for call in ("(lerp a #'ffffff' 0.5)", "(lerp #'ffffff' a 0.5)", "(lerp a b 0.5)"):
            assert value(consts + f"(color|none v {call})", "v") is None
        for call in ("(lerp none #'red' 0.5)", "(lerp none none 0.5)", "(lerp none #'red' 1)"):
            assert value(f"(color|none v {call})", "v") is None

    def test_the_type_includes_none_when_a_color_may_be_none(self):
        free = "(color|none a none) (color b #'red') "
        accepted(free + "(color|none v (lerp a b 0.5))")
        compile_error(free + "(color v (lerp a b 0.5))")
        compile_error(free + "(color v (lerp b a 0.5))")
        accepted(free + "(color v (lerp b b 0.5))")

    @pytest.mark.parametrize(
        "t, a, b, expected",
        [
            ("list[color|none]", "{none}", "{none}", [None]),
            ("list[color|none]", "{none #'red'}", "{none none}", [None, None]),
            ("list[color|none]", "{#'red' #'red'}", "{#'red' none}", ["#ff0000ff", None]),
            ("list[list[color|none]]", "{{none}}", "{{none}}", [[None]]),
        ],
    )
    def test_items_that_are_none_give_none(self, t, a, b, expected):
        src = f"({t} a const@{a}) ({t} b const@{b}) ({t} v (lerp a b 0.5))"
        assert value(src, "v") == expected

    def test_a_list_of_colors_that_is_none_gives_none(self):
        src = (
            "(list[color|none]|none a const@none) (list[color|none] b const@{none})"
            " (list[color|none]|none v (lerp a b 0.5))"
        )
        assert value(src, "v") is None

    def test_a_t_that_is_none_gives_none(self):
        src = "(real|none t const@none) (color|none v (lerp #'red' #'blue' t))"
        assert value(src, "v") is None

    def test_two_known_lists_whose_types_give_no_length(self):
        src = "(list[real] v (lerp (as list[real] {0 1}) (as list[real] {2 3}) 0.5))"
        assert value(src, "v") == [1, 2]
        compile_error(src.replace("{2 3}", "{2 3 4}"))

    def test_items_that_are_none_in_the_body_of_a_function(self):
        src = "(func f ((list[color|none] a)) (lerp a a 0.5)) (list[color|none] v (f {none}))"
        assert value(src, "v") == [None]

    def test_its_type(self):
        assert kind("(lerp 1 3 0.5)") == "real"
        has_type(K, "(lerp [0 0] [1 1] k)", "point")
        compile_error(f"{K} (int v (lerp 1 3 k))")
        compile_error(f"{K} (real v (lerp 0 [1 1] k))")

    def test_its_range_is_the_range_of_its_type(self):
        range_is(real("k", 0, 1), "(lerp 0 2 k)", None, None)


@rule("number-functions")
class TestClamped:
    @pytest.mark.parametrize(
        ("src", "expected"),
        [
            ("(real v (clamped 5 0 1))", 1),
            ("(real v (clamped -3 0 1))", 0),
            ("(real v (clamped 0.5 0 1))", 0.5),
            ("(int v (clamped 7 0 5))", 5),
            # With the ends the wrong way round, the last one counts.
            ("(real v (clamped 5 3 1))", 1),
            ("(point v (clamped [5 0.5] [0 0] [1 1]))", (1, 0.5)),
            ("(point v (clamped [-5 7] [-1 -2] [1 2]))", (-1, 2)),
        ],
    )
    def test_the_value(self, src, expected):
        assert value(src, "v") == expected

    def test_its_range_lets_a_prover_accept_an_opacity(self):
        accepted("(real k 1) (scene s (circle c (opacity (clamped k 0 1))))")
        compile_error("(real k 1) (scene s (circle c (opacity (clamped k 0 2))))")

    @pytest.mark.parametrize("call", ["(clamped 1 0)", "(clamped [1 2] 0 1)", "(clamped 'a' 0 1)"])
    def test_an_error(self, call):
        compile_error(f"(real v {call})")

    @pytest.mark.parametrize(
        ("call", "expected"),
        [
            ("(clamped k 0 1)", 1),
            ("(. (clamped p [0 0] [k 1]) 'x')", 5),
            ("(. (clamped p [0 0] [k 1]) 'y')", 1),
            ("(clamped n 0 1)", None),
        ],
    )
    def test_on_the_page(self, call, expected):
        src = f"(real k 5) (point p [7 3]) (real|none n none) (real|none v {call})"
        assert live(src)["v"] == expected

    def test_a_function_of_the_source_may_have_the_name(self):
        assert value("(func clamped ((real x)) (* 2 x)) (real v (clamped 4))", "v") == 8
