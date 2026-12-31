"""Conformance tests of the rule records (docs/spec/data-model.md)."""

from ..support import dependencies, mtpc, obj, reads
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


@rule("records")
class TestRec:
    def test_its_attributes_are_bound_or_const(self):
        accepted("(real k 1) (var s record (rec (real height k)))")
        accepted("(var s record (rec (real height const@1)))")
        compile_error("(var s record (rec (real width 1)))")
        compile_error("(var s record (rec (real width free@2)))")
        compile_error("(real k 1) (var s record (rec (real width free@k)))")

    def test_a_bound_attribute_reads_its_expression(self):
        d = mtpc("(real k 1) (real v (. (rec (real height k)) 'height'))")
        assert reads(obj(d, "v")["value"]) == [(d["names"]["k"], None)]

    def test_an_attribute_reads_those_before_it(self):
        accepted("(real k 1) (real v (. (rec (real a k) (real b (* 2 a))) 'b'))")
        compile_error("(real k 1) (real v (. (rec (real b (* 2 a)) (real a k)) 'b'))")

    def test_an_attribute_that_it_does_not_have(self):
        compile_error("(real k 1) (real v (. (rec (real a k)) 'b'))")

    def test_an_attribute_whose_value_breaks_its_type(self):
        compile_error("(real k 1) (var s record (rec (real a (/ 1 k))))")
        compile_error("(real k 1) (var s record (rec (string a k)))")

    def test_a_function_that_makes_a_record(self):
        src = "(real k 1) (func f ((real x)) (rec (real width x))) "
        accepted(src + "(real v (let ((q (f k))) q.width))")

    def test_a_variable_of_type_record_lists_no_attributes(self):
        src = "(real k 1) (interface tall (real height)) (var s {} (rec (real height k))) "
        accepted(src.format("tall") + "(real v s.height)")
        compile_error(src.format("record") + "(real v s.height)")

    @pytest.mark.parametrize(
        "made",
        [
            "(. {(rec (real a const@3))} 0)",
            "(. {(rec (real a const@1)) (rec (real a const@3))} 1)",
            "(let ((q {(rec (real a const@3))})) q[0])",
        ],
    )
    def test_a_const_attribute_in_a_list_holds_its_value(self, made):
        src = "(interface has-a (real a)) (list[has-a] xs {(rec (real a const@3))}) "
        d = mtpc(src + f"(real|none v (. {made} 'a'))")
        assert "'const': 3" in str(obj(d, "xs")["value"])
        assert "'const': 0" not in str(d["objects"])

    def test_a_const_attribute_in_a_list_that_breaks_its_type(self):
        accepted("(list xs {(rec (nonneg a const@3))})")
        compile_error("(list xs {(rec (nonneg a const@-3))})")
