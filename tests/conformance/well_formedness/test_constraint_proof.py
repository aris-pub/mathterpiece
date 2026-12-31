"""Conformance tests of the rule constraint-proof (docs/spec/well-formedness.md)."""

from mathterpiece.middle.compile import compile_source

from ..support import because
from ._shared import (
    CompileError,
    accepted,
    compile_error,
    examples,
    given,
    probe,
    pytest,
    rule,
    st,
    value,
)

OPS = {
    ">=": lambda lo, hi, c: lo >= c,
    ">": lambda lo, hi, c: lo > c,
    "<=": lambda lo, hi, c: hi <= c,
    "<": lambda lo, hi, c: hi < c,
}

SIDE = "(type side string (one-of 'l' 'r')) (func f ((side x)) x) "

PAIR = "(func f (((list[real] (length 2)) x)) 1) "


def meets(src: str, ok: bool) -> None:
    (accepted if ok else compile_error)(src)


@rule("constraint-proof")
class TestAKnownValue:
    @examples(40)
    @given(st.sampled_from(sorted(OPS)), st.integers(-5, 5), st.integers(-5, 5))
    def test_a_known_number_meets_a_comparison(self, op, x, c):
        meets(probe("real", f"({op} {c})") + f"(real v (probe {x}))", OPS[op](x, x, c))

    def test_a_known_number_by_name(self):
        accepted(probe("real", "(>= 0)") + "(real a const@2) (real v (probe a))")
        compile_error(probe("real", "(>= 0)") + "(real a const@-2) (real v (probe a))")

    def test_a_known_string_meets_a_choice(self):
        accepted(SIDE + "(string v (f 'l'))")
        compile_error(SIDE + "(string v (f 'x'))")

    def test_a_known_list_meets_a_length(self):
        accepted(PAIR + "(real v (f {1 2}))")
        compile_error(PAIR + "(real v (f {1 2 3}))")


@rule("constraint-proof")
class TestASubtype:
    def test_a_value_of_a_choice_type(self):
        accepted(SIDE + "(side s 'l') (string v (f s))")

    def test_a_free_string(self):
        compile_error(SIDE + "(string s 'l') (string v (f s))")

    def test_a_list_of_a_type_with_a_length(self):
        accepted(PAIR + "((list[real] (length 2)) xs {1 2}) (real v (f xs))")

    def test_a_free_list(self):
        compile_error(PAIR + "(list[real] xs {1 2}) (real v (f xs))")

    def test_a_number_whose_type_has_the_condition(self):
        accepted(probe("real", "(>= 0)") + "((real (>= 0)) a 1) (real v (probe a))")

    @pytest.mark.parametrize(
        "t, decl",
        [
            ("real", "(ratio a 1/2 (> 0))"),
            ("real", "(real a 0.5 (> 0))"),
            ("real", "(int a 1 (> 0))"),
            ("real", "(int a 1 (>= 1))"),
            ("ratio", "(ratio a 1/2 (> 0))"),
            ("ratio", "(int a 1 (> 0))"),
        ],
    )
    def test_a_number_whose_type_is_above_0(self, t, decl):
        accepted(probe(t, "(> 0)") + decl + " (real v (probe a))")

    @pytest.mark.parametrize(
        "t, decl",
        [
            ("real", "(ratio a -1/2 (< 0))"),
            ("real", "(real a -0.5 (< 0))"),
            ("real", "(int a -1 (< 0))"),
            ("ratio", "(ratio a -1/2 (< 0))"),
            ("ratio", "(int a -1 (< 0))"),
        ],
    )
    def test_a_number_whose_type_is_below_0(self, t, decl):
        accepted(probe(t, "(< 0)") + decl + " (real v (probe a))")

    def test_each_condition_on_its_own(self):
        # (> 0) is met because the type of a is a subtype, and (<= 2) because the range of a lies
        # inside it.
        accepted(probe("real", "(> 0) (<= 2)") + "(ratio a 1/2 (> 0) (<= 1)) (real v (probe a))")
        compile_error(
            probe("real", "(> 0) (< 1)") + "(ratio a 1/2 (> 0) (<= 1)) (real v (probe a))"
        )
        compile_error(probe("real", "(> 0)") + "(ratio a 1/2 (>= 0)) (real v (probe a))")


@rule("constraint-proof")
class TestARange:
    def test_a_sum_whose_range_lies_inside(self):
        k = "(real k 2 (>= 1) (<= 5)) "
        accepted(probe("real", "(> 0)") + k + "(real v (probe (+ k 1)))")
        accepted(probe("real", "(>= 2)") + k + "(real v (probe (+ k 1)))")
        compile_error(probe("real", "(> 2)") + k + "(real v (probe (+ k 1)))")
        accepted(probe("real", "(<= 6)") + k + "(real v (probe (+ k 1)))")
        compile_error(probe("real", "(< 6)") + k + "(real v (probe (+ k 1)))")

    @examples(60)
    @given(
        st.sampled_from(sorted(OPS)),
        st.integers(-6, 6),
        st.integers(0, 6),
        st.integers(-6, 6),
        st.integers(-8, 8),
    )
    def test_a_comparison_is_met_when_the_range_lies_inside_it(self, op, lo, w, shift, c):
        hi = lo + w
        src = probe("real", f"({op} {c})") + f"(real k {lo} (>= {lo}) (<= {hi}))"
        meets(src + f" (real v (probe (+ k {shift})))", OPS[op](lo + shift, hi + shift, c))

    @pytest.mark.parametrize("t", ["int", "ratio"])
    def test_a_range_of_ints_and_ratios(self, t):
        k = f"({t} k 2 (>= 1) (<= 5)) "
        accepted(probe(t, "(>= 2)") + k + f"({t} v (probe (+ k 1)))")
        compile_error(probe(t, "(> 2)") + k + f"({t} v (probe (+ k 1)))")

    @pytest.mark.parametrize("t", ["int", "ratio"])
    def test_an_int_or_a_ratio_with_one_bound_where_a_real_is_expected(self, t):
        k = f"({t} k 1 (>= 1)) ({t} j -1 (<= -1)) "
        accepted(k + "(scene s (circle c (r k)))")
        accepted(k + "(real v (+ k 1) (>= 0))")
        accepted(probe("real", "(>= 0)") + k + "(real v (probe k))")
        accepted(probe("real", "(< 0)") + k + "(real v (probe j))")
        compile_error(probe("real", "(>= 2)") + k + "(real v (probe k))")
        compile_error(probe("real", "(< 0)") + k + "(real v (probe k))")
        compile_error(probe("real", "(< -1)") + k + "(real v (probe j))")


def refusal(src: str) -> str:
    """The text of the error for a source that this rule refuses, without its place."""
    with pytest.raises(CompileError) as e:
        compile_source(src)
    because(e.value)
    return e.value.msg


@rule("constraint-proof")
class TestTheErrorForAnArgument:
    """The error for an argument of a call that may break a condition names the argument and the
    function, and what the function needs. It gives a value only when the value is known."""

    MIX = "(mix #'crimson' #'royalblue' VALUE)"
    NEEDS = ", and mix needs it in 0 to 1"
    GIVE = ": give what it reads conditions such as (>= 0) (<= 1)"

    def mix(self, before: str, value: str, after: str) -> str:
        return refusal(before + self.MIX.replace("VALUE", value) + after)

    @pytest.mark.parametrize(
        ("value", "shown"),
        [("1.01", "1.01"), ("101/100", "101/100"), ("(/ 101 100)", "101/100"), ("-2", "-2")],
    )
    def test_a_value_with_no_foreach_around_it(self, value, shown):
        assert self.mix("(color c ", value, ")") == f"argument 3 of mix is {shown}" + self.NEEDS
        in_a_function = self.mix("(func f ((real x)) ", value, ")")
        assert in_a_function == f"argument 3 of mix is {shown}" + self.NEEDS

    @pytest.mark.parametrize(
        ("before", "value", "after", "shown"),
        [
            ("(foreach k 200 (circle_ (fill ", "(/ k 100)", ")))", "101/100 for k = 101"),
            ("(foreach k 200 (circle_ (fill ", "(* k 0.01)", ")))", "1.01 for k = 101"),
            (
                "(foreach k 200 (let ((q (/ k 100))) (circle_ (fill ",
                "q",
                "))))",
                "101/100 for k = 101",
            ),
            (
                "(foreach i 3 (foreach k 100 (circle_ (fill ",
                "(/ (+ i k) 100)",
                "))))",
                "101/100 for i = 2, k = 99",
            ),
            # A foreach that the value does not read is not named.
            (
                "(foreach i 3 (foreach k 200 (circle_ (x i) (fill ",
                "(/ k 100)",
                "))))",
                "101/100 for k = 101",
            ),
            ("(foreach x {0 3 2} (circle_ (fill ", "x", ")))", "3 for x = 3"),
            ("(foreach p {[0 1] [2 0]} (circle_ (fill ", "p.x", ")))", "2 for p = [2 0]"),
            # A copy for which another branch of the if runs is not named.
            (
                "(foreach k 200 (circle_ (fill (if (> k 150) ",
                "(/ k 100)",
                " #'red'))))",
                "151/100 for k = 151",
            ),
            (
                "(foreach k 200 (circle_ (fill (if (= (mod k 2) 1) #'red' ",
                "(/ k 100)",
                "))))",
                "51/50 for k = 102",
            ),
            (
                "(foreach i 3 (foreach k 200 (circle_ (fill (if (= (+ i k) 150) ",
                "(/ k 100)",
                " #'red')))))",
                "3/2 for i = 0, k = 150",
            ),
        ],
    )
    def test_the_first_copy_that_breaks_the_condition(self, before, value, after, shown):
        found = self.mix("(scene s " + before, value, after + ")")
        assert found == f"argument 3 of mix is {shown}" + self.NEEDS

    @pytest.mark.parametrize(
        ("before", "value", "after", "past"),
        [
            ("(real t 0.5) (color c ", "t", ")", "below 0 or above 1"),
            ("(real t 0.5 (>= 0)) (color c ", "t", ")", "above 1"),
            ("(real t 0.5 (<= 1)) (color c ", "t", ")", "below 0"),
            ("(real t 0 (>= 0) (<= 2)) (color c ", "t", ")", "above 1 (its range is 0 to 2)"),
            (
                "(real t 0 (>= 0) (<= 1)) (scene s (foreach k 4 (circle_ (fill ",
                "(* t k 1/2)",
                "))))",
                "above 1 (its range is 0 to 1.5)",
            ),
            ("(func f ((real x)) ", "x", ") (color c (f 2))", "below 0 or above 1"),
            ("(motif m ((real p 1)) (circle c (fill ", "p", ")))", "below 0 or above 1"),
            # No copy for which the branch runs breaks the condition.
            (
                "(scene s (foreach k 200 (circle_ (fill (if (< (mod k 200) 100) ",
                "(/ k 100)",
                " #'red')))))",
                "above 1 (its range is 0 to 199/100)",
            ),
        ],
    )
    def test_a_value_that_is_not_known(self, before, value, after, past):
        found = self.mix(before, value, after)
        assert found == f"argument 3 of mix may be {past}" + self.NEEDS + self.GIVE

    @pytest.mark.parametrize(
        ("src", "message"),
        [
            ("(color c (rgb 255 0 0))", "argument 1 of rgb is 255, and rgb needs it in 0 to 1"),
            ("(color c (rgb 0 0 0 2))", "argument 4 of rgb is 2, and rgb needs it in 0 to 1"),
            (
                "(list[int] xs (repeated 1 -1))",
                "argument 2 of repeated is -1, and repeated needs it to be at least 0",
            ),
            (
                "(real x 0) (button b (move x (to 1) (duration 1) (ease (steps 2 (at 3)))))",
                "the argument at of steps is 3, and steps needs it in 0 to 1",
            ),
        ],
    )
    def test_other_built_in_functions(self, src, message):
        assert refusal(src) == message


@rule("form-types")
class TestTheErrorForAnArgumentOfAFunctionOfTheSource:
    @pytest.mark.parametrize(
        ("condition", "value", "message"),
        [
            ("(>= 0) (<= 1)", "2", "is 2, and f needs it in 0 to 1"),
            ("(> 0)", "0", "is 0, and f needs it to be above 0"),
            ("(> 0) (<= 2)", "3", "is 3, and f needs it to be above 0 and at most 2"),
            ("(< 5)", "5", "is 5, and f needs it to be below 5"),
            (
                "(> 0) (< 5)",
                "t",
                "may be 0 or less, or 5 or more, and f needs it to be above 0 and below 5:"
                " give what it reads conditions such as (> 0) (< 5)",
            ),
        ],
    )
    def test_a_number(self, condition, value, message):
        src = f"(real t 1) (func f (((real {condition}) x)) x) (real c (f {value}))"
        assert refusal(src) == f"argument 1 of f {message}"

    def test_the_first_copy_that_breaks_the_condition(self):
        f = "(func f ((real y) (unit x)) x) "
        src = f + "(scene s (foreach k 9 (circle_ (x (f k (/ k 4))))))"
        assert refusal(src) == "argument 2 of f is 5/4 for k = 5, and f needs it in 0 to 1"

    def test_a_choice(self):
        f = "(func f (((string (one-of 'a' 'b')) x)) x) (string t 'a') "
        choices = "(string (one-of 'a' 'b'))"
        assert refusal(f + "(string c (f 'c'))") == f"argument 1 of f is 'c', and f takes {choices}"
        assert refusal(f + "(string c (f t))") == (
            f"argument 1 of f may break the conditions of {choices}:"
            " give what it reads such conditions too"
        )

    def test_a_function_with_no_name(self):
        assert refusal("(real c ((fn ((unit x)) x) 2))") == (
            "argument 1 of the function is 2, and the function needs it in 0 to 1"
        )


@rule("form-types")
class TestTheErrorForAnArgumentOfAForm:
    """An attribute of a shape, an argument of a motif, a variant or an animation, and a default of
    a group have the error of an argument of a call."""

    @pytest.mark.parametrize(
        ("items", "message"),
        [
            (
                "(foreach k 200 (circle_ (opacity (/ k 100))))",
                "the argument opacity of circle is 101/100 for k = 101, and circle needs it"
                " in 0 to 1",
            ),
            (
                "(circle_ (opacity 2))",
                "the argument opacity of circle is 2, and circle needs it in 0 to 1",
            ),
            (
                "(circle c (r free@-1.5))",
                "the argument r of circle is -1.5, and circle needs it to be at least 0",
            ),
            (
                "(circle|none c (opacity 2))",
                "the argument opacity of circle is 2, and circle needs it in 0 to 1",
            ),
            (
                "(circle_ (opacity t))",
                "the argument opacity of circle may be above 1 (its range is 0 to 2), and circle"
                " needs it in 0 to 1: give what it reads conditions such as (>= 0) (<= 1)",
            ),
            (
                "(circle_ (dash {1 -2}))",
                "the argument dash of circle is {1 -2}, and circle takes list[(real (>= 0))]",
            ),
            (
                "(group g (defaults (opacity 2)) (circle c))",
                "the argument opacity of defaults is 2, and defaults needs it in 0 to 1",
            ),
            (
                "(foreach k 3 (group_ (defaults (stroke-width (- 1 k))) (circle_)))",
                "the argument stroke-width of defaults is -1 for k = 2, and defaults needs it to be"
                " at least 0",
            ),
        ],
    )
    def test_an_attribute(self, items, message):
        src = f"(real t 1 (>= 0) (<= 2)) (scene s {items})"
        assert refusal(src) == message

    MOTIFS = (
        "(motif m ((unit u)) (circle c (opacity u)))"
        " (variant v ((unit u)) (circle_ (opacity u)))"
        " (foreach i 2 (variant @'w-{i}' ((unit u)) (circle_ (opacity u)))) (real t 1) "
    )

    @pytest.mark.parametrize(
        ("items", "message"),
        [
            ("(m a (u 2))", "the argument u of m is 2, and m needs it in 0 to 1"),
            ("(m|none a (u 2))", "the argument u of m is 2, and m needs it in 0 to 1"),
            (
                "(foreach i 2 (foreach k 3 (m_ (x i) (u (/ k 1.6)))))",
                "the argument u of m is 1.25 for k = 2, and m needs it in 0 to 1",
            ),
            (
                "(m a (u t))",
                "the argument u of m may be below 0 or above 1, and m needs it in 0 to 1:"
                " give what it reads conditions such as (>= 0) (<= 1)",
            ),
            ("(v a (u 2))", "the argument u of v is 2, and v needs it in 0 to 1"),
            ("(v a (r -2))", "the argument r of v is -2, and v needs it to be at least 0"),
            ("(w-1 a (u 2))", "the argument u of w-1 is 2, and w-1 needs it in 0 to 1"),
        ],
    )
    def test_an_argument_of_a_motif_or_a_variant(self, items, message):
        assert refusal(self.MOTIFS + f"(scene s {items})") == message

    @pytest.mark.parametrize(
        ("effect", "message"),
        [
            ("(go 1 2)", "argument 2 of go is 2, and go needs it in 0 to 1"),
            (
                "(in-order (foreach k 3 (go k k)))",
                "argument 2 of go is 2 for k = 2, and go needs it in 0 to 1",
            ),
            (
                "(go 1 t)",
                "argument 2 of go may be below 0 or above 1, and go needs it in 0 to 1:"
                " give what it reads conditions such as (>= 0) (<= 1)",
            ),
        ],
    )
    def test_an_argument_of_an_animation(self, effect, message):
        src = "(real x 0) (real t 1) (animation go ((real y) (unit u)) (move x (to (+ y u)))) "
        assert refusal(src + f"(button b {effect})") == message

    def test_a_motif_of_another_file(self, tmp_path):
        lib = "(motif m ((unit u)) (circle c (opacity u)))"
        (tmp_path / "lib.mtp").write_text(lib, encoding="utf-8")
        with pytest.raises(CompileError) as e:
            compile_source("(import lib) (scene s (lib.m a (u 2)))", path=tmp_path / "main.mtp")
        assert e.value.msg == "the argument u of lib.m is 2, and lib.m needs it in 0 to 1"


@rule("constraint-proof", "unproved-conditions", "form-types")
class TestAnArgumentThatIsKnownAndMeetsTheConditions:
    """The range alone does not prove these values, and the prove step knows each of them."""

    AWAY = "(/ (* (- k 5) (- k 5)) 25)"

    @pytest.mark.parametrize(
        "call",
        [
            "(sum {0.5 0.25})",
            "(sin 1)",
            "(reduce {0.5 0.25} 0 (fn (a b) (+ a b)))",
            "(* (- 0.5 1) (- 0 1))",
        ],
    )
    def test_a_built_in_function_and_one_of_the_source(self, call):
        accepted(f"(color c (mix #'red' #'blue' {call}))")
        accepted(f"(func f ((unit x)) x) (real c (f {call}))")

    @pytest.mark.parametrize(
        "call", ["(sum {0.5 0.75})", "(sin -1)", "(reduce {0.5 2} 0 (fn (a b) (+ a b)))"]
    )
    def test_a_value_that_breaks_the_condition(self, call):
        compile_error(f"(color c (mix #'red' #'blue' {call}))")
        compile_error(f"(func f ((unit x)) x) (real c (f {call}))")

    @pytest.mark.parametrize(
        "item",
        [
            "(circle_ (fill (mix #'red' #'blue' AWAY)))",
            "(circle_ (fill (tint #'red' AWAY)))",
            "(circle_ (fill (rgb 1 1 1 AWAY)))",
            "(circle_ (x ((steps 2 (at AWAY)) 0.5)))",
            "(circle_ (x (sum (repeated 1 (- (* k k) k)))))",
            "(circle_ (x (f AWAY)))",
            "(circle_ (opacity AWAY))",
            "(let ((q (- k 5))) (circle_ (fill (mix #'red' #'blue' (/ (* q q) 25)))))",
        ],
    )
    def test_each_copy_of_a_foreach(self, item):
        src = "(func f ((unit x)) x) (scene s (foreach k COUNT ITEM))"
        src = src.replace("ITEM", item).replace("AWAY", self.AWAY)
        accepted(src.replace("COUNT", "11"))
        if "repeated" not in item:
            compile_error(src.replace("COUNT", "12"))

    def test_the_value_of_each_copy(self):
        src = "(foreach k 11 (color @'c-{k}' (mix #'red' #'blue' AWAY)))".replace("AWAY", self.AWAY)
        assert value(src, "c-0") == value(src, "c-10") == "#0000ffff"
        assert value(src, "c-5") == "#ff0000ff"

    @pytest.mark.parametrize("call", ["(mix #'red' #'blue' AWAY)", "(rgb (f AWAY) 0 0)"])
    def test_only_the_copies_for_which_a_branch_runs(self, call):
        src = (
            "(func f ((unit x)) x) (scene s (foreach k 20 (circle_ (fill (if TEST CALL #'red')))))"
        )
        src = src.replace("CALL", call.replace("AWAY", self.AWAY))
        accepted(src.replace("TEST", "(< k 11)"))
        compile_error(src.replace("TEST", "(< k 12)"))

    def test_a_value_known_only_while_drawing(self):
        color = "(circle_ (fill (mix #'red' #'blue' (* t (- k k)))))"
        compile_error(f"(real t 1) (scene s (foreach k 3 {color}))")
