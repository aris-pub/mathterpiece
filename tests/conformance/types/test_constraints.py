"""Conformance tests of the rule constraints (docs/spec/types.md)."""

from ..support import mtpc, obj
from ._shared import accepted, compile_error, pytest, rule


@rule("constraints")
class TestConstraints:
    def test_the_conditions(self):
        accepted("(real k 1 (>= 0) (< 2))")
        accepted("(list[int] xs {1 2} (length 2))")
        accepted("(string s 'a' (one-of 'a' 'b'))")

    @pytest.mark.parametrize(
        "src",
        ["(string s 'ab' (length 2))", "(int n 1 (one-of 1 2))", "(bool b true (one-of true))"],
    )
    def test_length_on_strings_and_one_of_on_other_types(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(bool b true (>= 0))",
            "(string s 'a' (>= 0))",
            "(real k 1 (length 2))",
            "(real k 1 (foo 2))",
            "(func f (((circle (>= 0)) c)) 1)",
            "(real a 1) (real k 1 (>= a))",
            "(list[int] xs {} (length -1))",
        ],
    )
    def test_any_other_condition_is_an_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize("c", ["a", "(* 1 2)", "(+ a 0)"])
    def test_a_number_known_when_compiling(self, c):
        accepted(f"(real a const@2) (real k 2 (>= {c}))")
        compile_error(f"(real a const@2) (real k 1 (>= {c}))")

    @pytest.mark.parametrize("src", ["((real (const)) k 1)", "((real (wrap 0 360)) k 1)"])
    def test_const_and_wrap_are_not_conditions(self, src):
        compile_error(src)


@rule("constraints")
class TestLengthOfAString:
    def test_a_string_of_another_length_is_an_error(self):
        compile_error("(string a 'abc' (length 2))")

    def test_the_condition_is_in_the_type(self):
        d = mtpc("(string a 'ab' (length 2))")
        assert obj(d, "a")["type"] == {"refine": "string", "constraints": [["length", 2]]}

    def test_a_string_not_known_is_not_proved_to_have_the_length(self):
        compile_error("(string b 'xyz') ((string (length 2)) a b)")
        compile_error("(string b 'xy') ((string (length 2)) a b)")

    def test_a_string_whose_type_has_the_length(self):
        accepted("((string (length 2)) b 'xy') ((string (length 2)) a b)")
        accepted("((string (one-of 'ab' 'cd')) b 'ab') ((string (length 2)) a b)")

    def test_a_bound_string_that_may_be_none_is_checked_while_drawing(self):
        d = mtpc("(string b 'xy') ((string|none (length 2)) a b)")
        bound = obj(d, "a")["value"]["bound"]
        assert bound[0] == "check" and bound[3] == [["length", 2]]

    def test_an_argument_of_another_length_is_an_error(self):
        f = "(func f (((string (length 2)) s)) s) "
        accepted(f + "(string v (f 'ab'))")
        compile_error(f + "(string v (f 'abc'))")
