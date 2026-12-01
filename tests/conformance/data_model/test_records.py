"""Conformance tests of the rule records (docs/spec/data-model.md)."""

from ._shared import RECORD, accepted, rule


@rule("records")
class TestRecords:
    @RECORD
    def test_a_record_holds_the_attributes_it_is_declared_with(self):
        m = accepted("(record style (real width 2)) (real v style.width)")
        assert (m.id("style.width"), None) in m.get("v").value.deps
