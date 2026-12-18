"""Conformance tests of the rule exact-numbers-to-reals (docs/spec/evaluation.md)."""

from ._shared import rule, value


@rule("exact-numbers-to-reals")
class TestExactNumbersToReals:
    def test_an_int_is_converted_to_the_nearest_real_ties_to_even(self):
        assert value("(real v (+ 9007199254740993 0.0))", "v") == 9007199254740992.0
        assert value("(real v (+ 9007199254740995 0.0))", "v") == 9007199254740996.0
