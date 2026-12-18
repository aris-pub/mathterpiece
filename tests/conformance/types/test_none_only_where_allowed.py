"""Conformance tests of the rule none-only-where-allowed (docs/spec/types.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("none-only-where-allowed")
class TestNoneOnlyWhereAllowed:
    SECANT = "(real theta 90) (real|none s (secd theta)) "
    NONE = "(real|none r none) "

    def test_an_argument_of_a_call(self):
        accepted(self.SECANT + "(real|none v (* 2 s))")
        compile_error(self.SECANT + "(real v (* 2 s))")

    @pytest.mark.parametrize("op", ["+", "-", "*", "/", "^", "mod"])
    def test_the_literal_none_is_an_argument_of_a_call(self, op):
        accepted(f"(real k 1) (real|none v ({op} k none))")
        compile_error(f"(real k 1) (real v ({op} k none))")
        compile_error(f"(real|none v ({op} 'a' none))")

    def test_an_attribute_of_a_shape_declared_with_none(self):
        accepted(self.NONE + "(scene s (circle|none c (pos [0 0]) (r r)))")
        compile_error(self.NONE + "(scene s (circle k (pos [0 0]) (r r)))")

    @pytest.mark.parametrize("src", [NONE + "(real v r)", "(bool|none c none) (real v (if c 1 2))"])
    def test_nowhere_else(self, src):
        compile_error(src)

    @pytest.mark.parametrize("items", ["1 none", "k none", "k (* 2 k) none"])
    def test_an_item_that_is_none_in_a_list(self, items):
        src = "(real k 1) (list[real|none] v {" + items + "})"
        accepted(src)
        compile_error(src.replace("real|none", "real"))


@rule("none-only-where-allowed")
class TestNoneAsACondition:
    def test_the_condition_of_an_if(self):
        compile_error("(bool|none c none) (real v (if c 1 2))")

    def test_active(self):
        compile_error(
            "(bool|none c none) (real k 0) (button b (active c) (move k (to 1) (duration 1)))"
        )
