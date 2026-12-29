"""Conformance tests of the rule type-forms (docs/spec/types.md)."""

from ._shared import accepted, compile_error, pytest, rule, same_meaning


@rule("type-forms")
class TestTypeForms:
    def test_list_and_func_take_types_in_brackets(self):
        assert accepted("(list[int] v {1 2})").get("v").value.value == [1, 2]
        accepted("(func f ((func[real real] h)) (h 1)) (real v (f sind))")

    @pytest.mark.parametrize("src", ["(real[int] v 1)", "(list[int real] v {1})"])
    def test_other_types_in_brackets_are_an_error(self, src):
        compile_error(src)

    def test_list_with_no_item_type_takes_the_type_of_its_value(self):
        same_meaning("(list v {1 2})", "(list[int] v {1 2})")

    @pytest.mark.parametrize("src", ["(list v)", "(func f ((list xs)) 1)"])
    def test_list_with_no_item_type_and_no_value(self, src):
        compile_error(src)

    def test_a_union_of_a_type_with_itself(self):
        same_meaning("(real|real v 1)", "(real v 1)")

    def test_the_type_forms_written_out(self):
        same_meaning("((type-apply list int) v {1 2})", "(list[int] v {1 2})")


@rule("type-forms")
class TestIntersections:
    def test_a_value_of_both_types(self):
        src = "(interface radial (real r)) (func f ((shape&radial o)) (+ o.r o.opacity)) "
        accepted(src + "(scene s (circle c)) (real v (f c))")
        compile_error(src + "(scene s (rect c)) (real v (f c))")
        compile_error(src + "(record q (real r 1)) (real v (f q))")

    def test_two_ranges(self):
        src = "(type low (real (<= 5))) (nonneg&low k 1) "
        accepted(src + "((real (>= 0) (<= 5)) j k)")
        compile_error(src + "((real (>= 0) (<= 4)) j k)")

    def test_two_kinds_of_number(self):
        accepted("(int&real k 1) (int j k)")

    def test_types_that_share_no_value(self):
        compile_error("(string&real k 1)")
