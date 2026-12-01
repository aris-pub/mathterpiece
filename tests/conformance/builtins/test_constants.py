"""Conformance tests of the rule constants (docs/spec/builtins.md)."""

import math

from ._shared import compile_error, kind, pytest, rule, value


@rule("constants")
class TestConstants:
    @pytest.mark.parametrize(
        "name, expected",
        [("pi", math.pi), ("tau", math.tau), ("euler", math.e)],
    )
    def test_each_is_the_binary64_number_nearest_its_value(self, name, expected):
        assert value(f"(real v {name})", "v") == expected

    @pytest.mark.parametrize("name", ["pi", "tau", "euler"])
    def test_each_is_a_real(self, name):
        assert kind(name) == "real"
        compile_error(f"(int v {name})")
