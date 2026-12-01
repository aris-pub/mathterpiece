"""Conformance tests of the rule angle-functions (docs/spec/builtins.md)."""

import math

from ._shared import (
    DEGREES,
    ROUNDED,
    K,
    accepted,
    compile_error,
    has_type,
    pytest,
    range_is,
    rule,
    value,
)

HALF_PI = math.pi / 2

# A range on which no function of this rule but asec and acsc evaluates to none.
WITHIN = "(real k 0.5 (>= 0.25) (<= 0.75))"

RADIANS = ["sin", "cos", "tan", "sec", "csc", "cot"]
DEGREE_FUNCTIONS = ["sind", "cosd", "tand", "secd", "cscd", "cotd"]
INVERSES = ["asin", "acos", "atan", "acot", "asec", "acsc"]
INVERSES_IN_DEGREES = ["asind", "acosd", "atand", "acotd", "asecd", "acscd"]


@rule("angle-functions")
class TestAngleFunctions:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(sin 0)", 0.0),
            ("(cos 0)", 1.0),
            ("(tan 0)", 0.0),
            ("(sec 0)", 1.0),
            ("(csc (/ pi 2))", 1.0),
            ("(sin (/ pi 2))", 1.0),
            ("(sind 90)", 1.0),
            ("(cosd 180)", -1.0),
            ("(secd 0)", 1.0),
            ("(cscd 90)", 1.0),
            pytest.param("(sind 30)", 0.5, marks=ROUNDED),
            pytest.param("(cosd 60)", 0.5, marks=ROUNDED),
            pytest.param("(tand 45)", 1.0, marks=ROUNDED),
            pytest.param("(cotd 45)", 1.0, marks=ROUNDED),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(asin 1)", HALF_PI),
            ("(asin -1)", -HALF_PI),
            ("(acos -1)", math.pi),
            ("(acos 1)", 0.0),
            ("(atan 0)", 0.0),
            ("(acot 0)", HALF_PI),
            ("(acot -1)", 3 * math.pi / 4),
            ("(asec -1)", math.pi),
            ("(acsc 1)", HALF_PI),
            ("(acsc -1)", -HALF_PI),
        ],
    )
    def test_the_inverse_functions_in_radians(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    @DEGREES
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(asind -0.5)", 330),
            ("(asind 1)", 90),
            ("(acosd -1)", 180),
            ("(atand -1)", 315),
            ("(acotd 0)", 90),
            ("(asecd -1)", 180),
            ("(acscd -1)", 270),
        ],
    )
    def test_the_inverse_functions_in_degrees_evaluate_to_an_angle(self, expr, expected):
        assert value(f"(real v (unwrap {expr}))", "v") == expected

    @DEGREES
    @pytest.mark.parametrize("f", INVERSES_IN_DEGREES)
    def test_an_angle_is_not_a_real(self, f):
        has_type("(real k 0.5 (>= -1) (<= 1))", f"({f} 1)", "angle")
        compile_error(f"(real v ({f} 1))")

    @DEGREES
    @pytest.mark.parametrize("f", DEGREE_FUNCTIONS)
    def test_the_functions_in_degrees_take_an_angle(self, f):
        accepted(f"(angle a 30) (real|none v ({f} a))")

    @pytest.mark.parametrize("f", RADIANS + DEGREE_FUNCTIONS + INVERSES)
    def test_each_function_on_reals_evaluates_to_a_real(self, f):
        decls = "(real k 2 (>= 2) (<= 3))" if f in ("asec", "acsc") else WITHIN
        has_type(decls, f"({f} k)", "real")
        compile_error(f"{decls} (int v ({f} k))")
        compile_error(f"(real v ({f} 'a'))")

    @pytest.mark.parametrize("f", ["sin", "cos", "sind", "cosd"])
    def test_the_range_of_sine_and_cosine(self, f):
        range_is("(real k 1)", f"({f} k)", -1.0, 1.0)

    @pytest.mark.parametrize("f", ["tan", "sec", "tand", "secd"])
    def test_the_range_of_the_others_is_their_type(self, f):
        range_is("(real k 1 (>= 0) (<= 1))", f"({f} k)", None, None)

    @pytest.mark.parametrize("f", ["csc", "cot", "cscd", "cotd"])
    def test_the_range_of_the_others_is_their_type_away_from_poles(self, f):
        range_is("(real k 1 (>= 1) (<= 1.5))", f"({f} k)", None, None)

    @pytest.mark.parametrize("f", ["asin", "atan", "acsc"])
    def test_the_range_of_asin_atan_and_acsc(self, f):
        decls = "(real k 2 (>= 2) (<= 3))" if f == "acsc" else "(real k 0.5 (>= -1) (<= 1))"
        range_is(decls, f"({f} k)", -HALF_PI, HALF_PI)

    @pytest.mark.parametrize("f", ["acos", "acot", "asec"])
    def test_the_range_of_acos_acot_and_asec(self, f):
        decls = "(real k 2 (>= 2) (<= 3))" if f == "asec" else "(real k 0.5 (>= -1) (<= 1))"
        range_is(decls, f"({f} k)", 0.0, math.pi)

    @DEGREES
    @pytest.mark.parametrize("f", INVERSES_IN_DEGREES)
    def test_the_range_of_the_inverses_in_degrees_is_their_type(self, f):
        arg = "k" if f in ("asecd", "acscd") else "(/ k 3)"
        range_is(K, f"(unwrap ({f} {arg}))", 0, 360)
