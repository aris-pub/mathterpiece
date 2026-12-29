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
            "((list (real (>= 0))) v {1 2})",
            "(real k 1) ((list (real (>= 0))) v {k 2})",
            "((real (int 1)) v 1)",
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
        assert obj(d, "a")["value"]["type"] == {"where": "string", "conditions": [["length", 2]]}

    def test_a_string_not_known_is_not_proved_to_have_the_length(self):
        compile_error("(string b 'xyz') ((string (length 2)) a b)")
        compile_error("(string b 'xy') ((string (length 2)) a b)")

    def test_a_string_whose_type_has_the_length(self):
        accepted("((string (length 2)) b 'xy') ((string (length 2)) a b)")
        accepted("((string (one-of 'ab' 'cd')) b 'ab') ((string (length 2)) a b)")

    def test_a_bound_string_that_may_be_none_is_checked_while_drawing(self):
        d = mtpc("(string b 'xy') ((string|none (length 2)) a b)")
        held = obj(d, "a")["value"]
        assert held["bound"][0] == "check"
        assert held["type"]["union"][0]["conditions"] == [["length", 2]]

    def test_an_argument_of_another_length_is_an_error(self):
        f = "(func f (((string (length 2)) s)) s) "
        accepted(f + "(string v (f 'ab'))")
        compile_error(f + "(string v (f 'abc'))")


POS = "(type pos2 real (>= 0)) "
SIDE = "(type side string (one-of 'a' 'bb')) "


@rule("constraints")
class TestConditionsOnATypeThatHasConditions:
    @pytest.mark.parametrize(
        "src",
        [
            POS + "((pos2 (<= 5)) a {})",
            POS + "(pos2 a {} (<= 5))",
            POS + "(pos2|none a {} (<= 5))",
            "(type pos2 real|none (>= 0)) (pos2 a {} (<= 5))",
            "(real a {} (>= 0) (<= 5) (>= -3) (<= 8))",
            "(nonneg a {} (<= 5))",
            POS + "(func f ((pos2 x (<= 5))) x) (real v (f {}))",
            POS + "(func f (((pos2 (<= 5)) x)) x) (real v (f {}))",
        ],
    )
    def test_a_comparison_added_to_a_comparison(self, src):
        accepted(src.format("3"))
        compile_error(src.format("-1"))
        compile_error(src.format("6"))

    def test_the_condition_that_holds_fewer_values(self):
        accepted("(real a 1 (>= 0) (>= 1))")
        compile_error("(real a 1 (> 1) (>= 1))")
        compile_error("(real a 1 (>= 1) (> 1))")
        compile_error("(real a 1 (<= 1) (< 1))")
        compile_error("(real a 1 (>= 2) (>= 0))")

    def test_conditions_that_no_value_meets(self):
        compile_error("(real a 1 (>= 2) (<= 0))")
        compile_error("(list[int] xs {1 2} (length 2) (length 3))")
        compile_error("(string s 'ab' (length 2) (length 3))")
        compile_error("((list[int] (length 2)) xs {1 2} (length 3))")
        compile_error("(string s 'a' (one-of 'a') (one-of 'b'))")

    def test_choices(self):
        accepted(SIDE + "(side s 'bb' (length 2))")
        compile_error(SIDE + "(side s 'a' (length 2))")
        compile_error(SIDE + "(side s 'cc' (length 2))")
        accepted(SIDE + "(side s 'bb' (one-of 'bb' 'c'))")
        compile_error(SIDE + "(side s 'a' (one-of 'bb' 'c'))")
        compile_error(SIDE + "(side s 'c' (one-of 'bb' 'c'))")
        accepted("(real s 1 (one-of 1 3) (<= 2))")
        compile_error("(real s 3 (one-of 1 3) (<= 2))")

    def test_the_type_in_the_mtpc_holds_each_condition(self):
        d = mtpc(POS + "((pos2 (<= 5)) a 1)")
        assert obj(d, "a")["value"]["type"] == {
            "where": "real",
            "conditions": [[">=", 0], ["<=", 5]],
        }


@rule("constraints")
class TestTheConditionsOfTheItemsOfAListOfNItems:
    LISTS = ["((list[(real (>= 0))] (length 2)) xs {})", "(list[(real (>= 0))] xs {} (length 2))"]

    @pytest.mark.parametrize("src", LISTS)
    def test_each_item_meets_the_conditions_of_its_type(self, src):
        accepted(src.replace("{}", "{1 2}"))
        compile_error(src.replace("{}", "{-1 2}"))
        compile_error(src.replace("{}", "{1 2 3}"))

    def test_a_list_or_none(self):
        src = "((list[(real (>= 0))]|none (length 2)) xs X)"
        accepted(src.replace("X", "none"))
        accepted(src.replace("X", "{1 2}"))
        (item,) = {
            str(obj(mtpc(src.replace("X", v)), "xs")["value"]["type"]) for v in ("none", "{1 2}")
        }
        assert "'>=', 0" in item and "'length', 2" in item

    def test_the_default_value_holds_the_default_of_each_item(self):
        m = accepted("((list[(real (>= 1))] (length 2)) xs)")
        assert m.get("xs").value.value == [1, 1]


@rule("constraints")
class TestConditionsInTheMtpc:
    @pytest.mark.parametrize(
        "src, written",
        [
            ("(ratio n 1/2 (one-of 1/2 1/3 2))", ["one-of", [[1, 2], [1, 3], [2, 1]]]),
            ("(ratio|none n 1/2 (one-of 1/2))", ["one-of", [[1, 2]]]),
            ("(type half ratio (one-of 1/2)) (half n)", ["one-of", [[1, 2]]]),
            ("(real n 1 (one-of 1 1/4))", ["one-of", [1, 0.25]]),
            ("(int n 1 (one-of 1 9007199254740993))", ["one-of", [1, "9007199254740993"]]),
            ("(complex n 1i (one-of 1i 2))", ["one-of", [[0, 1], [2, 0]]]),
            ("(point n [0 0] (one-of [0 0] [1 2]))", ["one-of", [[0, 0], [1, 2]]]),
            ("(bool n true (one-of true))", ["one-of", [True]]),
            ("(list[ratio] n {1/2} (one-of {1/2} {}))", ["one-of", [[[1, 2]], []]]),
            ("(ratio n 1/2 (<= 2/3))", ["<=", [2, 3]]),
            ("(ratio n 1/2 (<= 2))", ["<=", [2, 1]]),
            ("(ratio n 1/2 (<= 0.5))", ["<=", [1, 2]]),
            # An int below 4/3 is an int up to 1.
            ("(int n 1 (< 4/3))", ["<=", 1]),
            ("(int n 1 (<= 9007199254740993))", ["<=", "9007199254740993"]),
            ("(real n 1/2 (<= 3/4))", ["<=", 0.75]),
        ],
    )
    def test_a_condition_holds_its_values_exactly(self, src, written):
        d = mtpc(src)
        t = obj(d, "n")["value"]["type"]
        t = t["union"][0] if "union" in t else t
        assert t["conditions"] == [written]


@rule("constraints")
@pytest.mark.parametrize(
    "src",
    [
        "(real a 1 2)",
        "(real a 1 (sin 2))",
        "(real a 5 (<= 0 9))",
        "(real a 5 (<=))",
        "(real a 5 (one-of))",
        "(list[real] a {5} (length 1 2))",
        "(func f ((real x 1 2)) x)",
        "(func f (((real 3) x)) x)",
        "(func f (((real (>= 0 1)) x)) x)",
        "(motif m ((real x 1 2)) (circle_))",
        "(interface i (real x 3))",
        "(interface i (real x (>= 0 1)))",
        "(type t real 3)",
        "(type t real (>= 0 1))",
        "(type t real (sin 1))",
        "(record r (real a 1 2))",
    ],
)
def test_an_item_that_is_no_condition(src):
    compile_error(src)
