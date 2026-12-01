"""Conformance tests of the rule point-functions (docs/spec/builtins.md)."""

from ._shared import (
    DEGREES,
    POLAR,
    REAL_LIMIT,
    K,
    compile_error,
    has_type,
    pytest,
    range_is,
    rule,
    value,
)


@rule("point-functions")
class TestPointFunctions:
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(polar 2 90)", (0.0, 2.0)),
            ("(polar 2 0)", (2.0, 0.0)),
            ("(polar 1 180)", (-1.0, 0.0)),
            ("(polar 3 270)", (0.0, -3.0)),
        ],
    )
    def test_polar(self, expr, expected):
        assert value(f"(point v {expr})", "v") == expected

    @DEGREES
    def test_polar_takes_an_angle(self):
        assert value("(angle a 450 (const)) (point v (polar 2 a))", "v") == (0.0, 2.0)

    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(dist [0 0] [3 4])", 5.0),
            ("(dist [1 1] [1 1])", 0.0),
            ("(dist [-1 0] [2 4])", 5.0),
        ],
    )
    def test_dist(self, expr, expected):
        assert value(f"(real v {expr})", "v") == expected

    def test_types(self):
        has_type(K, "(polar k k)", "point")
        has_type(K, "(dist [0 0] [k k])", "real")
        compile_error(f"{K} (real v (polar k k))")
        compile_error(f"{K} (point v (dist [0 0] [k k]))")
        compile_error("(real v (dist [0 0] 1))")
        compile_error("(point v (polar [0 0] 1))")

    def test_the_range_of_dist(self):
        range_is("(real k 1)", "(dist [0 0] [k k])", 0.0, REAL_LIMIT)
        range_is(K, "(dist [0 0] [k k])", 0.0, REAL_LIMIT)

    @POLAR
    def test_there_is_no_to_polar(self):
        compile_error("(point v (to-polar [1 0]))")
