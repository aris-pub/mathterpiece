"""Conformance tests of the rule keys-without-none (docs/spec/builtins.md)."""

from ._shared import accepted, compile_error, pytest, rule

PS = "(list[real] ps {0 1}) "


@rule("keys-without-none")
class TestKeysWithoutNone:
    @pytest.mark.parametrize(
        "t, f", [("real|none", "min"), ("real|none", "max"), ("list[real]", "distinct")]
    )
    def test_a_key_that_may_be_none(self, t, f):
        compile_error(PS + f"({t} v ({f} ps (key (fn ((real p)) (/ 1 p)))))")

    @pytest.mark.parametrize(
        "t, f", [("real|none", "min"), ("real|none", "max"), ("list[real]", "distinct")]
    )
    def test_a_key_with_a_default(self, t, f):
        accepted(PS + f"({t} v ({f} ps (key (fn ((real p)) (or? (/ 1 p) 0)))))")
