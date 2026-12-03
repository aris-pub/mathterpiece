"""Conformance tests of the rule values (docs/spec/data-model.md)."""

from ._shared import accepted, rule


@rule("values")
class TestValues:
    def test_equal_values_are_the_same_value(self):
        m = accepted("(real v const@(+ 1 2)) (real w const@3)")
        assert m.get("v").value.value == m.get("w").value.value == 3
