"""Conformance tests of the rule angle-conversions (docs/spec/builtins.md)."""

import math

from ._shared import (
    DEGREES,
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

FUNCTIONS = ["rad", "turn", "deg", "to-rad", "to-turn"]


@rule("angle-conversions")
class TestAngleConversions:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(rad pi)", 180.0),
            ("(rad 1)", 180 / math.pi),
            ("(turn 0.5)", 180.0),
            ("(turn 2)", 720.0),
            ("(deg 7)", 7.0),
            ("(deg -30)", -30.0),
            ("(to-rad 180)", math.pi),
            ("(to-rad 90)", math.pi / 2),
            ("(to-turn 90)", 0.25),
            ("(to-turn 720)", 2.0),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    @pytest.mark.parametrize("f", FUNCTIONS)
    def test_each_evaluates_to_a_real(self, f):
        assert kind(f"({f} 7)") == "real"
        has_type(K, f"({f} k)", "real")
        compile_error(f"{K} (int v ({f} k))")
        compile_error(f"(real v ({f} 'a'))")

    @pytest.mark.parametrize("f", FUNCTIONS)
    def test_the_range_is_the_range_of_the_type(self, f):
        range_is("(real k 0.5 (>= 0) (<= 1))", f"({f} k)", None, None)

    @DEGREES
    @pytest.mark.parametrize("f, expected", [("to-rad", math.pi / 2), ("to-turn", 0.25)])
    def test_to_rad_and_to_turn_take_an_angle(self, f, expected):
        assert value(f"(angle a 450 (const)) (real v ({f} a))", "v") == expected
        accepted(f"(angle a 30) (real v ({f} a))")
