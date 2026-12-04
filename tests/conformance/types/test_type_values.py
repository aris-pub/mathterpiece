"""Conformance tests of the rule type-values (docs/spec/types.md)."""

from ._shared import (
    accepted,
    compile_error,
    pytest,
    rule,
    same_meaning,
)


@rule("type-values")
class TestTypeValues:
    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(real v)", 0),
            ("(int v)", 0),
            ("(ratio v)", 0),
            ("(complex v)", 0),
            ("(real v (>= 1))", 1),
            ("(bool v)", False),
            ("(string v)", ""),
            ("(point v)", (0, 0)),
            ("(list[int] v)", []),
            ("(list[int] v (length 2))", [0, 0]),
            ("(real|none v)", None),
            ("(string v (one-of 'b' 'a'))", "b"),
            ("(string v (one-of 'b' 'ab') (length 2))", "ab"),
            ("(string v (length 0))", ""),
            ("((string|none (length 2)) v)", None),
            ("(func f ((real x) (real y)) y) (real v (f 1))", 0),
        ],
    )
    def test_the_default_value_of_a_type(self, src, expected):
        assert accepted(src).get("v").value.value == expected

    @pytest.mark.parametrize(
        "src",
        [
            "(string v (length 2))",
            "(string v (one-of 'a' 'b') (length 2))",
            "(motif m (((string (length 2)) k)) (text c k)) (scene s (m a))",
        ],
    )
    def test_a_string_of_a_length_that_the_empty_string_breaks_has_no_default(self, src):
        compile_error(src)

    def test_the_default_color_is_black(self):
        same_meaning("(color v)", "(color v #'#000000')")

    def test_a_type_that_holds_only_an_upper_bound(self):
        assert accepted("(real v (<= -1))").get("v").value.value == -1

    def test_the_first_choice_that_meets_the_other_conditions(self):
        assert accepted("((int (one-of 5 1) (<= 3)) v)").get("v").value.value == 1

    @pytest.mark.parametrize(
        "src", ["(real v (> 1))", "(motif m ((circle c)) (circle_ (r 1))) (scene s (m a))"]
    )
    def test_leaving_out_a_value_of_a_type_with_no_default_is_an_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "params, rest",
        [
            ("(circle k)", ""),
            ("((real (> 1)) k)", ""),
            ("(point|circle k)", ""),
            ("(positioned k)", ""),
            ("(func[real real] k)", ""),
            ("((string (length 2)) k)", ""),
            ("((list[(real (> 1))] (length 2)) k)", ""),
            ("((string (one-of 'a') (one-of 'b')) k)", ""),
            ("(real a) (circle k)", "1"),
            ("(real a) (circle k) (real b)", "1"),
        ],
    )
    def test_a_call_may_not_leave_out_an_argument_of_a_type_with_no_default(self, params, rest):
        compile_error(f"(func f ({params}) 1) (real v (f {rest}))")

    @pytest.mark.parametrize(
        "params",
        [
            "(real k)",
            "(circle|none k)",
            "((real (>= 1)) k)",
            "((real (> 1)) k 2)",
            "(list[(real (> 1))] k)",
            "(func[unit real] k sind)",
            "(font k)",
            "(real a) (real|none k)",
        ],
    )
    def test_a_call_may_leave_out_an_argument_with_a_default_value(self, params):
        accepted(f"(func f ({params}) 1) (real v (f))")

    def test_an_argument_of_a_type_with_no_default_is_passed(self):
        accepted("(scene s (circle c (r 1))) (func f ((circle k)) k.r) (real v (f c))")

    def test_a_call_of_the_function_in_its_own_body(self):
        compile_error("(func[real] f ((int n) (circle c)) (if (< n 1) 0 (f (- n 1))))")

    @pytest.mark.parametrize(
        "src", ["(list[(real (> 1))] v (length 2))", "(string v (one-of 'a') (one-of 'b'))"]
    )
    def test_a_variable_of_a_type_with_no_default(self, src):
        compile_error(src)


@rule("type-values")
class TestTheDefaultOfANumberTypeThatZeroBreaks:
    @pytest.mark.parametrize(
        "conditions, expected",
        [
            ("(>= 1)", 1),
            ("(>= 1) (< 3)", 1),
            ("(>= 1) (<= 3)", 1),
            ("(<= -1)", -1),
            ("(> -3) (<= -1)", -1),
            ("(> 0) (<= 3)", 3),
            ("(< 0) (>= -3)", -3),
            ("(> -1)", 0),
            ("(>= 0) (< 3)", 0),
        ],
    )
    @pytest.mark.parametrize("t", ["int", "ratio", "real"])
    def test_the_bound_that_the_type_holds(self, t, conditions, expected):
        assert accepted(f"({t} v {conditions})").get("v").value.value == expected
        assert accepted(f"(({t} {conditions}) v)").get("v").value.value == expected
        call = accepted(f"(func f ((({t} {conditions}) k)) k) ({t} v (f))")
        assert call.get("v").value.value == expected

    @pytest.mark.parametrize("conditions", ["(> 0)", "(< 0)", "(> 0) (< 3)", "(> 1)", "(< -1)"])
    @pytest.mark.parametrize("t", ["int", "ratio", "real"])
    def test_a_type_with_no_default(self, t, conditions):
        compile_error(f"({t} v {conditions})")
        compile_error(f"(list[({t} {conditions})] v (length 2))")
        compile_error(f"(func f ((({t} {conditions}) k)) 1) (int v (f))")
        accepted(f"({t}|none v {conditions})")

    @pytest.mark.parametrize(
        "conditions", ["(>= 2) (<= 0)", "(<= -1) (>= 3)", "(>= 2) (< 2)", "(> 0) (<= -1)"]
    )
    @pytest.mark.parametrize("t", ["int", "ratio", "real"])
    def test_a_bound_that_breaks_another_condition(self, t, conditions):
        compile_error(f"({t} v {conditions})")
        compile_error(f"(list[({t} {conditions})] v (length 2))")
        compile_error(f"(func f ((({t} {conditions}) k)) 1) (int v (f))")
        compile_error(f"(motif m ((({t} {conditions}) k)) (circle c (r 1))) (scene s (m a))")
        compile_error(f"(record p ({t} v {conditions}))")
        accepted(f"({t}|none v {conditions})")

    @pytest.mark.parametrize("conditions", ["(>= 1.5)", "(>= 1/2)", "(<= -1.5)", "(> 0) (<= 2.5)"])
    def test_an_int_whose_bound_is_not_a_whole_number_has_no_default(self, conditions):
        # The bound is not an int, so it is not a value of the type.
        compile_error(f"(int v {conditions})")
        compile_error(f"(func f (((int {conditions}) k)) 1) (int v (f))")
        compile_error(f"(motif m (((int {conditions}) k)) (circle c (r 1))) (scene s (m a))")
        accepted(f"(int v 2 {conditions.replace('<= -', '>= -')})")
        accepted(f"(real v {conditions})")

    def test_an_int_whose_bound_is_a_whole_number_written_as_a_real(self):
        assert accepted("(int v (>= 2.0))").get("v").value.value == 2

    def test_a_parameter_of_a_motif(self):
        src = "(motif m (((real (> 0) (<= 3)) k)) (circle_ (r k))) (scene s (m d)) (real v d.k)"
        m = accepted(src)
        assert m.get("d").attrs["k"].value == 3
        compile_error(src.replace("(<= 3)", "(< 3)"))
