"""Tests of docs/spec/types.md, written from the spec alone."""

from fractions import Fraction

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


def after(src: str, movement: str):
    """The page of a source after one press of a button with the movement."""
    page = live(f"{src} (button press {movement})")
    page.press("press")
    return page


UNION = "the conditions of a type inside a union are never checked"


@rule("what-a-type-is", "constraint-proof", "written-values")
class TestConditionsInsideAUnion:
    @pytest.mark.parametrize(
        "src",
        [
            "(nonneg|string v -5)",
            "(list[nonneg|string] l {-1 'a'})",
            "((type-union (int (<= 3)) (int (>= 7))) k 5)",
            "(record r (nonneg|string v -5))",
            "(motif m ((nonneg|string v)) (circle c)) (scene s (m a (v -5)))",
            "(func f ((nonneg|string x)) 1) (int a (f -1))",
            "(func[nonneg|string] f ((real x)) x)",
            "(real k 1) (nonneg|string v k)",
            "(real k 1) (func f ((nonneg|string x)) 1) (int a (f k))",
            "(nonneg|string v 1) (button b (jump v -1))",
        ],
    )
    def test_a_value_that_breaks_the_condition_of_its_member_is_refused(self, src):
        compile_error(src)

    def test_a_value_that_meets_it_is_held(self):
        src = "((type-union (int (<= 3)) (int (>= 7))) k 3) (int j k)"
        assert live(src).values("k", "j") == [3, 3]


@rule("membership")
class TestMembership:
    @pytest.mark.parametrize(
        "decls, test, held",
        [
            ("(real k 1.5)", "(is k (int (>= 2)))", False),
            ("(ratio q 4/2)", "(is q int)", True),
            ("(list[real] xs {1 2})", "(is xs (list[real] (length 2)))", True),
            ("(list[real] xs {1 2.5})", "(is xs list[int])", False),
            ("(list[real|none] xs {1 none})", "(is xs list[real])", False),
            ("(angle a 20)", "(is a real)", False),
            ("(func f ((real x)) x)", "(is f func[int real])", True),
            ("(func f ((real x)) x)", "(is f func[real string])", False),
            ("(string q 'abc')", "(is q (string (length 3)))", True),
        ],
    )
    def test_a_value_is_in_a_type_exactly_when_it_is_in_the_set(self, decls, test, held):
        assert live(f"{decls} (bool b {test})")["b"] is held

    def test_the_test_is_worked_out_again_while_drawing(self):
        page = after("(real k 1.5) (bool a (is k int)) (int b (if (is k int) k 7))", "(jump k 3)")
        assert page.values("a", "b") == [True, 3]

    @pytest.mark.parametrize(
        "decls, x, t",
        [
            ("", "[1 2]", "(real x)"),
            ("(point p const@[1 2])", "p", "(real x)"),
            ("(point|none p [1 2])", "p", "(real x)"),
            ("", "{1 2}", "(int length)"),
            ("", "'abc'", "(int length)"),
            ("", "#'red'", "(real r)"),
            ("(scene s (circle c)) (var v shape c)", "v", "(real r)"),
            ("(record r (real a 1)) (var v record r)", "v", "(real a)"),
        ],
    )
    def test_a_value_with_the_attributes_is_in_the_interface(self, decls, x, t):
        assert live(f"(interface has {t}) {decls} (bool b (is {x} has))")["b"] is True

    def test_the_branch_that_needs_an_interface_runs(self):
        src = "(point|none p [1 2]) (real b (if (is p positioned) p.x 9))"
        assert live(src)["b"] == 1

    MOVES = "(real k 0) (animation go ((real v)) (jump k v)) (movement mm k (to 1)) "

    @pytest.mark.parametrize(
        "x, t",
        [
            ("mm", "movement"),
            ("mm", "instant"),
            ("(move k (to 1) (duration 2))", "movement"),
            ("(go 1)", "go"),
            ("(go 1)", "movement"),
            ("(in-order (go 1))", "movement-group"),
        ],
    )
    def test_a_movement_is_in_its_types(self, x, t):
        assert live(f"{self.MOVES} (bool b (is {x} {t}))")["b"] is True

    @pytest.mark.parametrize(
        "x, t",
        [("(go 1)", "movement-group"), ("mm", "go"), ("(move k (to 1) (duration 2))", "instant")],
    )
    def test_a_movement_is_not_in_the_other_types(self, x, t):
        assert live(f"{self.MOVES} (bool b (is {x} {t}))")["b"] is False

    def test_a_built_in_function_is_in_its_function_type(self):
        assert live("(bool b (is sind func[real real]))")["b"] is True


PAGE = """(real k 0) (bool on true) (scene s (circle c)) (canvas v s) (readout rd 'a')
(formula ff $'x') (display dd ff) (slider sl k (from 0) (to 1)) (button bt (jump k 1))
(play pl (move k (to 1) (duration 1))) (stepper st (move k (to 1) (duration 1))) (toggle tg on) """
ALL = """canvas readout display slider button play stepper toggle view control component page-object
writer listener jumper mover shape scene formula record movement""".split()
VIEW, JUMPER, MOVER = (
    x.split()
    for x in (
        "view component page-object",
        "jumper control writer component page-object",
        "mover control writer component page-object",
    )
)


@rule("the-types")
class TestTypesOfThePageObjects:
    @pytest.mark.parametrize(
        "name, types",
        [
            ("v", ["canvas", *VIEW]),
            ("rd", ["readout", *VIEW]),
            ("dd", ["display", *VIEW]),
            ("sl", ["slider", *JUMPER]),
            ("tg", ["toggle", *JUMPER]),
            ("bt", ["button", *MOVER]),
            ("pl", ["play", *MOVER]),
            ("st", ["stepper", *MOVER]),
        ],
    )
    def test_a_component_is_in_exactly_the_types_of_the_table(self, name, types):
        tests = "".join(f"{{(is {name} {t})}} " for t in ALL)
        text = live(PAGE + f"(readout z f'{tests}')").text("z").split()
        assert {t for t, held in zip(ALL, text, strict=True) if held == "true"} == set(types)

    @fault(22, "a variable that holds a movement gives a .mtpc that the page does not load")
    def test_a_variable_holds_a_movement(self):
        assert live("(movement m none (duration 1)) (var v movement m) (real k 1)")["k"] == 1


@rule("type-forms")
class TestIntersections:
    TWO = "(interface ax (real x)) (interface ay (real y)) "
    SUM = "(func f ((ax&ay o)) (+ o.x o.y)) "

    def test_a_value_in_both_is_accepted(self):
        src = (
            self.TWO + self.SUM + "(scene s (rect c (pos [2 3]))) (real k (f c)) (real j (f [1 2]))"
        )
        assert live(src).values("k", "j") == [5, 3]

    @pytest.mark.parametrize(
        "src",
        [
            SUM + "(record r (real x 1)) (real k (f r))",
            "(record r (real x 1)) (var v ax&ay r) (real k v.y)",
            "(interface w (real width)) (func g ((ax&w o)) o.width)"
            " (scene s (circle c)) (real k (g c))",
        ],
    )
    def test_a_value_in_the_first_alone_is_refused(self, src):
        compile_error(self.TWO + src)


@rule("subtypes")
class TestSubtypes:
    @pytest.mark.parametrize(
        "src, held",
        [
            ("(int k 1 (> 0.5)) (func f (((int (>= 1)) x)) x) (int j (f k))", 1),
            ("(int k 1 (one-of 1 2 4) (<= 3)) (int j k (one-of 1 2 3))", 1),
            ("(int k 2 (>= 1) (<= 3)) (int j k (one-of 1 2 3 5))", 2),
            ("(string k 'ab' (one-of 'ab' 'cd')) (string j k (length 2))", "ab"),
        ],
    )
    def test_conditions_are_compared_as_sets(self, src, held):
        assert live(src)["j"] == held

    @pytest.mark.parametrize(
        "src, held",
        [
            ("(int k 1 (one-of 1 2 4)) (int j k (>= 1) (<= 4))", 1),
            ("(real k 2 (one-of 0.5 2)) (real j k (> 0))", 2),
            ("(int k 2 (one-of 2 4)) (func f (((int (>= 1)) x)) x) (int j (f k))", 2),
            ("(bool k true) (bool j k (one-of true false))", True),
            (
                "(color k #'red' (one-of #'red' #'blue')) (color j k (one-of #'ff0000' #'blue'))",
                "#ff0000ff",
            ),
        ],
    )
    def test_choices_that_all_meet_a_condition_meet_it(self, src, held):
        assert live(src)["j"] == held

    F = "(func f ((func[real real] g)) (g 0.5)) "

    @pytest.mark.parametrize(
        "src",
        [
            "(func h ((unit x)) x) (real a (f h))",
            "(func h ((real x) (real y 5)) (+ x y)) (real a (f h))",
            "(func h ((real x)) (/ 1 x)) (real a (f h))",
            "(real a (f sqrt))",
        ],
    )
    def test_a_function_on_fewer_values_or_with_a_wider_result_is_refused(self, src):
        compile_error(self.F + src)

    def test_a_function_on_more_values_with_a_narrower_result_is_accepted(self):
        src = self.F + "(func h ((real|none x)) (round (or? x 3))) (real a (f h))"
        assert live(src)["a"] == 1

    def test_func_is_no_subtype_of_a_function_type(self):
        compile_error(self.F + "(func g ((func h)) (f h)) (func t ((string x)) x) (real a (g t))")

    REFINED = "the conditions of a parameter are not checked when a built-in function calls it"

    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] l (map {-1 1} (fn ((nonneg x)) x)))",
            "(real k 1) (func g ((nonneg x)) (sqrt x)) (list[real] l (map {k 1} g))",
            "(list[real] l (where {-1 1} (fn ((nonneg x)) true)))",
            "(real r (reduce {-1 1} 0 (fn ((nonneg a) (real b)) (+ a b))))",
        ],
    )
    def test_a_function_on_part_of_the_items_is_refused(self, src):
        compile_error(src)

    BARS = (
        "(variant bar ((nonneg p 1)) (rect_ (width 0.8) (height p)))"
        " (scene s (rect r (width 3)) (bar b)) "
    )

    @pytest.mark.parametrize("items", ["{b r}", "{r b}", "{b b}"])
    def test_a_list_of_a_subtype(self, items):
        src = self.BARS + f"(func f ((list[rect] q)) q.length) (int n (f {items}))"
        assert live(src)["n"] == 2


@rule("constraints")
class TestConditionsTogether:
    @pytest.mark.parametrize(
        "src",
        [
            "(int o 3 (one-of 3 5)) (int j o (one-of 3 5 7) (<= 4))",
            "(list[(int (one-of 3 5) (<= 4))] i const@{5})",
            "(list[(int (one-of 3 5))] o {3}) (list[(int (one-of 3 5) (<= 4))] j o)",
            "(bool b true) (bool c b (one-of true))",
            "(string o 'ab' (one-of 'ab' 'c')) (string s o (one-of 'ab' 'c') (length 1))",
            "(func f ((string s 'a' (one-of 'a' 'b'))) s) (string a (f 'zz'))",
            "(func f ((list[int] l {1 2} (length 2))) l[1]) (int a (f {1}))",
        ],
    )
    def test_each_condition_is_checked(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src, name, held",
        [
            ("(foreach i 3 (real @'k-{i}' 5 (>= i)))", "k-1", 5),
            ("(foreach i 3 (list[int] @'k-{i}' (range 0 i) (length i)))", "k-2", [0, 1]),
            (
                "(motif m ((int n const@2 (>= 1))) (circle c) (real q const@1 (<= n)))"
                " (scene s (m a))",
                "a.q",
                1,
            ),
        ],
    )
    def test_a_condition_with_a_value_known_in_each_copy(self, src, name, held):
        assert live(src)[name] == held


HOUR = "(type hour (modular int 0 12)) "


@rule("modular-types")
class TestModularTypes:
    @pytest.mark.parametrize(
        "src, name, held",
        [
            ("((modular int 1 13) m 0)", "m", 12),
            ("((modular real -180 180) r 180)", "r", -180),
            (HOUR + "(hour h 11) (hour a (- 3 h))", "a", 4),
            ("(angle a 350) (angle b (- a))", "b", 10),
            ("(func f ((angle x)) (unwrap x)) (real k -10) (real b (f k))", "b", 350),
            ("(motif m ((angle t)) (circle c)) (scene s (m b (t -10)))", "b.t", 350),
            ("(real|none q 370) (angle|none b q)", "b", 10),
            ("(real k 725) (angle a (if (> k 0) k 3))", "a", 5),
            ("(angle a 1) (let ((b (+ a 400))) (real c (unwrap b)))", "c", 41),
        ],
    )
    def test_a_number_is_brought_into_the_interval(self, src, name, held):
        assert live(src)[name] == held

    def test_an_item_that_is_written_wraps(self):
        src = "(func[angle] an ((real x)) x) (list[angle] l {(an 1) (an 2)}) (real k 725)"
        assert after(src, "(jump l[0] k)")["l"] == [5, 2]

    @pytest.mark.parametrize(
        "src",
        [
            "(hour h 1.5)",
            "(real k 1.5) (hour h k)",
            "(ratio k 3/2) (hour h k)",
            "(real k 1.5) (hour h 1) (button b (jump h k))",
            "(func f ((hour h)) (unwrap h)) (int a (f 1.5))",
            "(func[hour] f ((real x)) x)",
        ],
    )
    def test_a_real_is_no_value_of_a_modular_int(self, src):
        compile_error(HOUR + src)

    # The nearest binary64 number to -1e-20 mod 360 is 360 itself, which the type leaves out.
    @pytest.mark.parametrize("x", ["-1e-20", "(* -1 1e-20)"])
    def test_hi_is_left_out_when_folded(self, x):
        assert live(f"(angle a {x})")["a"] == 0

    def test_hi_is_left_out_while_drawing(self):
        assert live("(real k -1e-20) (angle a k)")["a"] == 0


@rule("type-values")
class TestDefaultValues:
    @pytest.mark.parametrize(
        "decl, held",
        [
            ("(real v (>= -5) (<= -1))", -5),
            ("(real v (> -5) (<= -1))", -1),
            ("(int v (> 1) (<= 5))", 5),
            ("(ratio v (>= 1/2))", Fraction(1, 2)),
            ("(real v (> 1) (>= 2))", 2),
            ("(int v (one-of 3 0 5) (<= 2))", 0),
            ("(int v (one-of 7 8 9) (> 7) (< 9))", 8),
            ("(real|none v (one-of 4 5))", None),
            ("((modular real 5 7) v)", 6),
            ("((modular int 5 8) v)", 6),
            ("(list[(real (>= 2))] v (length 2))", [2, 2]),
            ("(list[real|none] v (length 2))", [None, None]),
            ("(var v shape|none)", None),
        ],
    )
    def test_the_first_row_that_matches(self, decl, held):
        assert live(decl)["v"] == held

    @pytest.mark.parametrize(
        "decl",
        [
            "(int v (>= 0.5) (<= 5))",
            "(real v (>= 1) (> 1))",
            "(real v (>= 1) (<= 0))",
            "(int v (one-of 3 5) (<= 2))",
            "(list[(real (> 2))] v (length 2))",
        ],
    )
    def test_a_type_with_no_default_value(self, decl):
        compile_error(decl)


@rule("known-lengths")
class TestKnownLengths:
    @pytest.mark.parametrize(
        "decls, last, held",
        [
            ("(real s 1) (bool b true) (list[real] xs (if b {s 0 1} {0 1 s}))", 2, 1),
            ("(func f ((real s)) {s 1 s}) (real k 4) (list[real] xs (f k))", 2, 4),
            ("(real s 1) (list ys {{s 1} {2 3}}) (list[real] xs ys[1])", 1, 3),
            ("(real s 1) (list[real] xs const@{s 2})", 1, 2),
        ],
    )
    def test_the_last_item_is_never_none_and_the_next_one_may_be(self, decls, last, held):
        assert live(f"{decls} (real v xs[{last}])")["v"] == held
        compile_error(f"{decls} (real v xs[{last + 1}])")

    @pytest.mark.parametrize(
        "src",
        [
            "(real s 1) (bool b true) (list[real] xs (if b {s 0 1} {0 1})) (real z xs[1])",
            "(real s 1) (list ys {{s 1} {2 3 4}}) (real z ys[1][1])",
            "(list[list[int]] ys {{1 2} {3 4}} (length 2)) (int z ys[0][0])",
            "(list[real] f {1 2}) (list[real] xs const@f) (real z xs[0])",
        ],
    )
    def test_a_length_that_is_not_known(self, src):
        compile_error(src)


VARIANTS = """(motif dot ((nonneg size 1)) (circle c (r size)) (circle d))
(variant big ((nonneg k 2)) (dot_ (size (* 10 k)))) (scene s (big b) (dot e)) """
SQUARES = """(variant sq ((nonneg side 1)) (rect_ (width side) (height side)))
(variant red ((nonneg z 2)) (sq_ (side z) (fill #'red'))) """


@rule("motif-and-variant-types")
class TestVariants:
    def test_a_variant_of_a_motif_is_of_the_type_of_the_motif(self):
        assert live(VARIANTS + "(bool m (is b dot))")["m"] is True

    def test_a_variant_of_a_variant_goes_where_the_other_does(self):
        src = SQUARES + "(scene s (red r)) (func f ((sq t)) t.width) (real a (f r))"
        assert live(src)["a"] == 2

    def test_a_motif_is_not_of_the_type_of_its_variant(self):
        compile_error(VARIANTS + "(func f ((big q)) q.size) (real a (f e))")

    def test_an_attribute_that_the_shape_sets_is_not_set_again(self):
        compile_error(SQUARES + "(scene s (red r (side 3)))")

    SET = "(variant red ((nonneg k 2)) (dot_ (size k) (defaults (fill #'red') (stroke-width k)))) "
    DOT = "(motif dot ((nonneg size 1)) (circle c (r size))) "

    def test_the_defaults_of_the_variant_win(self):
        page = live(self.DOT + self.SET + "(scene s (red b (defaults (fill #'blue'))))")
        assert page["b.c.fill"] == "#ff0000ff"

    def test_the_other_defaults_of_the_variant_stay(self):
        page = live(self.DOT + self.SET + "(scene s (red b (defaults (opacity 0.5))))")
        assert page.values("b.c.opacity", "b.c.stroke-width") == [0.5, 2]

    BAR = "(variant bar ((nonneg p 0)) (rect_ (width 0.8) (height (* 5 p)))) (scene s (bar b)) "

    def test_an_attribute_that_reads_no_parameter_is_const(self):
        assert live(self.BAR + "(real c (/ 1 b.width))")["c"] == 1.25


@rule("parameters")
class TestParameters:
    @pytest.mark.parametrize(
        "src",
        [
            "(let ((g (fn x (* 2 x)))) (real a (g 1)))",
            "(let ((g (fn (x y) 1))) (real a 1))",
            "(func f () (let ((g (fn x (* 2 x)))) (g 1)))",
            "(string s (type-of (fn x 1)))",
        ],
    )
    def test_a_bare_parameter_needs_an_expected_function_type(self, src):
        compile_error(src)

    def test_a_default_value_of_the_type_is_used_for_an_argument_left_out(self):
        src = "(func g ((real x (>= 1)) (list[int] l) (point p)) f'{x} {l} {p}') (string d (g))"
        assert live(src)["d"] == "1.0 {} [0.0 0.0]"


@rule("form-types")
class TestTypesOfExpressions:
    @pytest.mark.parametrize(
        "src, held",
        [
            ("(real k 1) (real a (or? k 'x'))", 1),
            ("(int k 1) (int a (or? k 2.5))", 1),
            ("(real k 1) (real a (or? k none))", 1),
            ("(real a (or? 1 'x'))", 1),
        ],
    )
    def test_or_with_an_x_that_is_never_none_has_the_type_of_x(self, src, held):
        assert live(src)["a"] == held

    @pytest.mark.parametrize(
        "src",
        [
            "(bool b (= {} {}))",
            "(bool b (none? {}))",
            "(string s (type-of {}))",
            "(func f () {})",
            "(bool b (= {none} {none}))",
            "(func f ((bool b)) (if b {} {}))",
            "(let ((q {{} {}})) (real a 1))",
            "(interface long (int length)) (var p long {})",
            "(interface long (int length)) (var p long {'a' {{} 2.5} true})",
        ],
    )
    def test_an_empty_list_needs_an_expected_type(self, src):
        compile_error(src)

    def test_a_member_chosen_while_drawing_has_the_attributes_of_every_member(self):
        src = "(scene s (group g (circle c (x 2)) (rect d (x 3)))) (int i 1 (>= 0) (<= 1)) "
        assert live(src + "(let ((w g[i])) (real a w.x))")["a"] == 3
        compile_error(src + "(let ((w g[i])) (real a w.r))")


@rule("unproved-conditions", "writes-to-conditions")
class TestAUnionOnThePage:
    @pytest.mark.parametrize(
        "src, held",
        [
            ("(nonneg|string|none q a)", None),
            ("(bool t true) (nonneg|string|none q (if t a 'x'))", None),
            ("(func[nonneg|string|none] f ((real x)) x) (nonneg|string|none q (f a))", None),
            (
                "(motif m () (nonneg|string|none u a) (circle c)) (scene s (m b))"
                " (nonneg|string|none q b.u)",
                None,
            ),
        ],
    )
    def test_a_bound_value_that_breaks_the_condition_is_none(self, src, held):
        assert after(f"(real a 1) {src}", "(jump a -1)")["q"] is held

    def test_a_folded_result_that_breaks_the_condition_is_none(self):
        src = "(func[nonneg|string|none] f ((real x)) x) (nonneg|string|none q (f -1))"
        assert live(src)["q"] is None

    @pytest.mark.parametrize(
        "decl, held",
        [
            ("((type-union (int (<= 3)) (int (>= 7))) v 8)", 8),
            ("((type-union (string (one-of 'a')) (string (length 2))) v 'bc')", "bc"),
            ("(list[list[int]|list[string]] v {{1} {'a'} {}})", [[1], ["a"], []]),
            (
                "(interface long (int length)) (var v long {'a' {1} {'a' {1} true}})",
                ["a", [1], ["a", [1], True]],
            ),
        ],
    )
    def test_a_known_value_is_written_with_the_member_that_holds_it(self, decl, held):
        assert live(decl)["v"] == held

    def test_a_string_goes_where_a_number_was(self):
        assert after("(nonneg|string v 5)", "(jump v 'x')")["v"] == "x"


@rule("membership")
class TestMembershipOfInterfacesWhileDrawing:
    TYPES = "(interface has (real r)) (interface wide (real width)) (scene s (circle c) (ring g)) "

    @pytest.mark.parametrize(
        "first, then, t, held",
        [
            ("c", "g", "has&wide", [False, True]),
            ("g", "c", "has&wide", [True, False]),
            ("c", "g", "shape&wide", [False, True]),
            ("c", "g", "circle&has", [True, False]),
        ],
    )
    def test_a_variable_that_holds_a_shape(self, first, then, t, held):
        page = live(
            f"{self.TYPES} (var v shape {first}) (bool b (is v {t})) (button b1 (jump v {then}))"
        )
        found = [page["b"]]
        page.press("b1")
        assert [*found, page["b"]] == held

    def test_the_branch_reads_the_attribute(self):
        src = self.TYPES + "(point|string v [1 2]) (real b (if (is v positioned) v.x 9))"
        assert live(src)["b"] == 1
        assert after(src, "(jump v 'abc')")["b"] == 9

    @pytest.mark.parametrize(
        "f, t, held",
        [
            ("sind", "func[int real]", True),
            ("sind", "func[real int]", False),
            ("sind", "func[real real real]", False),
            ("dist", "func[real real]", False),
            ("sqrt", "func[real real]", False),
            ("sqrt", "func[nonneg real]", True),
            ("round", "func", True),
        ],
    )
    def test_a_built_in_function(self, f, t, held):
        assert live(f"(bool b (is {f} {t}))")["b"] is held


@rule("modular-types")
class TestTheSameModularValueWhileDrawing:
    @pytest.mark.parametrize("x", ["0.1", "725.3", "-0.1", "359.99999999999994", "-1e-20"])
    def test_a_folded_value_equals_the_value_while_drawing(self, x):
        page = live(
            f"(angle a {x}) (real k {x}) (angle b k) (func[angle] f ((real x)) x)"
            " (angle c (f k)) (bool same (and (= a b) (= a c)))"
        )
        assert page["same"] is True

    def test_a_variable_in_the_body_of_a_motif_wraps(self):
        src = "(real k 1) (motif m () (angle a (* 400 k)) (circle c)) (scene s (m b))"
        assert live(src)["b.a"] == 40
        assert after(src, "(jump k -1)")["b.a"] == 320


@rule("motif-and-variant-types")
class TestAVariantOfAVariant:
    @pytest.mark.parametrize("argument", ["(width 3)", "(height 3)", "(fill #'blue')"])
    def test_no_attribute_that_one_of_the_two_sets_is_set_again(self, argument):
        compile_error(SQUARES + f"(scene s (red r {argument}))")

    def test_the_other_attributes_are_set(self):
        page = live(SQUARES + "(scene s (red r (z 4) (x 3) (opacity 0.5) (rx 1)))")
        assert page.values("r.width", "r.x", "r.opacity", "r.rx", "r.side") == [4, 3, 0.5, 1, 4]

    @pytest.mark.parametrize("prm", ["side", "width", "z"])
    def test_a_parameter_has_the_name_of_no_attribute_below(self, prm):
        compile_error(SQUARES + f"(variant top ((nonneg {prm} 1)) (red_ (z {prm})))")

    def test_a_const_attribute_counts_the_copies_of_a_foreach(self):
        src = "(variant bar ((nonneg p 0)) (rect_ (width 3) (height p))) (scene s (bar b)) "
        assert live(src + "(foreach i (round b.width) (real @'q-{i}' i))")["q-2"] == 2


@rule("subtypes")
class TestFunctionsThatABuiltInFunctionCalls:
    @pytest.mark.parametrize(
        "x",
        [
            "(sorted {k 1} g)",
            "(distinct {k 1} (key g))",
            "(map {1 2} (fn (((int (one-of 1 5)) x)) x))",
            "(map {k} (fn ((nonneg x)) x))",
        ],
    )
    def test_items_outside_the_type_of_the_parameter(self, x):
        compile_error(f"(real k 1) (func g ((nonneg x)) (sqrt x)) (list[real] v {x})")

    @pytest.mark.parametrize(
        "x, held",
        [
            ("(map {j 4} g)", [1, 2]),
            ("(map {1 5} (fn (((int (one-of 1 5)) x)) x))", [1, 5]),
            ("(map (map {k} (fn x (abs x))) g)", [1]),
        ],
    )
    def test_items_inside_it(self, x, held):
        src = "(real k 1) (real j 1 (>= 0)) (func g ((nonneg x)) (sqrt x))"
        assert live(f"{src} (list[real] v {x})")["v"] == held


@rule("form-types")
class TestAnOrThatMayUseItsDefault:
    @pytest.mark.parametrize("d", ["2.5", "none", "'x'"])
    def test_the_type_holds_the_type_of_the_default(self, d):
        compile_error(f"(int|none k 1) (int a (or? k {d}))")


@rule("constraints", "constraint-proof", "check-bodies-once", "type-values")
class TestConditionsKnownInEachCopy:
    def test_each_copy_brings_a_write_into_its_own_condition(self):
        page = live(
            "(real a -9) (foreach i 3 (real @'k-{i}' 5 (>= i)))"
            " (button b1 (jump k-1 a)) (button b2 (jump k-2 a))"
        )
        page.press("b1")
        page.press("b2")
        assert page.values("k-0", "k-1", "k-2") == [5, 1, 2]

    def test_a_bound_copy_is_none_where_it_breaks_its_own_condition(self):
        src = "(real a 1) (foreach i 3 (real|none @'k-{i}' a (>= i)))"
        assert after(src, "(jump a 0)").values("k-0", "k-1", "k-2") == [0, None, None]

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 3 (real @'k-{i}' 1 (>= i)))",
            "(foreach i 3 (real @'k-{i}' (> i)))",
            "(foreach i 3 (list[int] @'k-{i}' {1} (length i)))",
            "(real a 1) (foreach i 3 (real @'k-{i}' a (>= i)))",
            "(motif m ((int n const@2)) (circle c) (real q const@1 (<= n))) (scene s (m a))",
        ],
    )
    def test_a_copy_that_breaks_it(self, src):
        compile_error(src)
