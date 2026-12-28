"""Conformance tests of the rule records (docs/spec/data-model.md)."""

from ..support import dependencies
from ._shared import accepted, compile_error, pytest, rule

FONT = "(font serif (family 'serif') (style 'normal') (weight 400) (size 12)) "


@rule("records")
class TestRecords:
    def test_a_record_holds_the_attributes_it_is_declared_with(self):
        m = accepted("(record style (real width 2)) (real v style.width)")
        assert (m.id("style.width"), None) in dependencies(m)

    def test_an_attribute_of_a_font_is_read(self):
        accepted(FONT + "(real|none v serif.size)")

    @pytest.mark.parametrize(
        "src",
        [
            "(slider sl serif.size (from 1) (to 20))",
            "(button b (move serif.size (to 3) (duration 1)))",
            "(button b (jump serif.weight 700))",
            "(movement m serif.size (to 3) (duration 1))",
            "(animation a () (move serif.size (to 3) (duration 1)))",
            "(animation a () (move serif.size (to 3) (duration 1))) (button b (a))",
        ],
    )
    def test_no_writer_writes_to_an_attribute_of_a_font(self, src):
        compile_error(FONT + src)
