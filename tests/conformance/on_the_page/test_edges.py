"""The cases at the edges of rules of docs/spec/evaluation.md, well-formedness.md, scene.md and
page-interface.md: an end of a range, the smallest number of copies, two values that are equal."""

import itertools
import json
import math
from fractions import Fraction

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.parse import ParseError

from ..live import live
from ..support import accepted, compile_error, in_folder

rule = pytest.mark.rule


@rule("known-condition-takes-one-branch")
class TestKnownConditions:
    @pytest.mark.parametrize(
        ("test", "holds"),
        [
            ("(<= 1 1)", True),
            ("(>= 1 1)", True),
            ("(< 1 1)", False),
            ("(> 1 1)", False),
            ("(<= 2 1)", False),
            ("(>= 1 2)", False),
            ("(= 1 1.0)", True),
            ("(!= 1 1)", False),
            ("(not (= 1 2))", True),
            ("(and (<= 1 1) (> 2 1))", True),
            ("(or (< 1 1) (> 1 2))", False),
            ("(is 1 int)", True),
            ("(is 1.5 int)", False),
            ("(none? none)", True),
        ],
    )
    def test_only_the_branch_that_runs_is_typed(self, test, holds):
        first, second = ("7", "'a'") if holds else ("'a'", "7")
        assert live(f"(real v (if {test} {first} {second}))")["v"] == 7
        compile_error(f"(real v (if {test} {second} {first}))")


@rule("prover-finds-ranges")
class TestRangesHoldEveryValue:
    """The range of a call holds each value that it has, so a condition that one of them breaks is
    refused."""

    ENDS = [(-1, 0), (-1, 3), (0, 0), (0, 2), (-3, -1), (1, 1), (1, 3), (-2, 2)]
    CALLS = {
        "+": lambda a, b: a + b,
        "-": lambda a, b: a - b,
        "*": lambda a, b: a * b,
        "/": lambda a, b: Fraction(a, b) if b else None,
        "mod": lambda a, b: a - b * (a // b) if b else None,
        "min": min,
        "max": max,
        "^": lambda a, b: None if a == 0 and b < 0 else Fraction(a) ** b,
    }

    @pytest.mark.parametrize("call", CALLS)
    def test_of_two_ints(self, call):
        for (a, b), (c, d) in itertools.product(self.ENDS, self.ENDS):
            found = [self.CALLS[call](x, y) for x in range(a, b + 1) for y in range(c, d + 1)]
            values = [v for v in found if v is not None]
            if not values:
                continue
            src = (
                f"(func probe (((real CONDITION) x)) x) (int m {a} (>= {a}) (<= {b}))"
                f" (int n {c} (>= {c}) (<= {d})) (real|none v (probe ({call} m n)))"
            )
            if len(values) < 2 and a == b and c == d:
                continue
            for end, op in ((max(values), "<"), (min(values), ">")):
                compile_error(src.replace("CONDITION", f"({op} {end})"))

    @pytest.mark.parametrize(
        ("divisor", "low", "high"),
        [
            # When the range of the divisor holds 0, the whole number limit (Rule range-rules).
            ((-1, 3), -1e150, 1e150),
            ((0, 3), -1e150, 1e150),
            ((-3, 0), -1e150, 1e150),
            ((2, 3), 2, 3),
            ((-3, -2), -3, -2),
        ],
    )
    def test_of_a_division_by_an_int(self, divisor, low, high):
        src = (
            "(func probe (((real CONDITIONS) x)) x)"
            f" (int n {divisor[1] or -1} (>= {divisor[0]}) (<= {divisor[1]}))"
            " (real|none v (probe (/ 6 n)))"
        )
        accepted(src.replace("CONDITIONS", f"(>= {low}) (<= {high})"))
        compile_error(src.replace("CONDITIONS", f"(> {low}) (<= {high})"))
        compile_error(src.replace("CONDITIONS", f"(>= {low}) (< {high})"))


@rule("ranges")
class TestTheRangeOfAReadOfAnAttribute:
    """A read of a bound or const attribute has the range of its expression, as a read of a
    variable has."""

    K = "(real k 1 (>= 1) (<= 2)) (func f () (* 2 k)) (scene s (circle c (r X))) "

    @pytest.mark.parametrize(
        ("value", "low", "high"),
        [("k", 1, 2), ("(* 3 k)", 3, 6), ("(f)", 2, 4), ("const@5", 5, 5), ("(max k 1.5)", 1.5, 2)],
    )
    def test_a_bound_or_const_attribute(self, value, low, high):
        src = self.K.replace("X", value) + "((real CONDITIONS) v c.r)"
        accepted(src.replace("CONDITIONS", f"(>= {low}) (<= {high})"))
        compile_error(src.replace("CONDITIONS", f"(> {low})"))
        compile_error(src.replace("CONDITIONS", f"(< {high})"))

    def test_a_free_attribute_has_the_range_of_its_type(self):
        src = self.K.replace("X", "5") + "((real CONDITIONS) v c.r)"
        accepted(src.replace("CONDITIONS", "(>= 0)"))
        compile_error(src.replace("CONDITIONS", "(<= 5)"))


@rule("variables")
class TestAVariableThatReadsNoContainer:
    @pytest.mark.parametrize(
        "value",
        [
            "4",
            "(+ 1 3)",
            "(let ((z 4)) z)",
            "(let ((z 1) (w (+ z 1))) (* 2 w))",
            "((fn ((real x)) (* 2 x)) 2)",
            "(f 4)",
            "(if (< 1 2) 4 5)",
            "{1 4}[1]",
        ],
    )
    def test_is_free(self, value):
        src = f"(func f ((real x)) x) (real v {value}) (slider s v (from 0) (to 9))"
        page = live(src)
        assert page["v"] == 4
        page["v"] = 7
        assert page["v"] == 7

    @pytest.mark.parametrize(
        "value",
        ["k", "(+ k 0)", "(let ((z k)) z)", "(f)", "(g)", "((fn ((real x)) (* k x)) 1)", "xs[0]"],
    )
    def test_is_bound_when_it_reads_one(self, value):
        src = "(real k 4) (func f () k) (func g () (f)) (list[real] xs {k 2})"
        src += f" (real v {value})"
        page = live(src)
        page["k"] = 8
        assert page["v"] == 8
        compile_error(src + " (slider s v (from 0) (to 9))")


@rule("canvas-pan-and-zoom")
class TestTheEndsOfAZoom:
    @pytest.mark.parametrize("zoom", ["1 1", "0.5 0.5", "1 4", "0.1 1"])
    def test_ends_that_are_equal_or_in_order(self, zoom):
        accepted(f"(scene s (circle c)) (canvas v (zoom {zoom}) s)")

    @pytest.mark.parametrize("zoom", ["2 1", "0 1", "-1 1", "1 0"])
    def test_ends_that_are_not(self, zoom):
        compile_error(f"(scene s (circle c)) (canvas v (zoom {zoom}) s)")


@rule("one-declaration-per-scope")
class TestOneNameInEachCopy:
    @pytest.mark.parametrize("count", [0, 1])
    def test_one_copy_or_none(self, count):
        accepted(f"(int j const@3) (foreach i {count} (real @'v-{{j}}' i))")

    def test_two_copies_that_declare_one_name(self):
        compile_error("(int j const@3) (foreach i 2 (real @'v-{j}' i))")


@rule("mtpc-defaults")
class TestTheValuesThatMostEntriesHave:
    @pytest.mark.parametrize(
        ("radii", "shared"), [([5], None), ([5, 5], 5), ([5, 5, 6], 5), ([5, 6], None)]
    )
    def test_a_value_of_two_entries_is_written_once(self, radii, shared):
        shapes = " ".join(f"(circle c{i} (r {r}))" for i, r in enumerate(radii))
        doc = json.loads(write(compile_source(f"(scene s {shapes})")))
        found = doc["defaults"].get("circle", {}).get("r")
        assert (found and found["free"]) == shared
        circles = [o for o in doc["objects"] if o["kind"] == "circle"]
        assert [("r" not in o["attrs"]) for o in circles] == [r == shared for r in radii]


@rule("writable-targets")
class TestAnObjectChosenWhileDrawing:
    TWO = (
        "(bool on true) (scene s (group g (circle a (r 1))) (group h (circle b (r 1)))) "
        "(motif m () (circle c (r 1))) "
    )

    @pytest.mark.parametrize(
        "target", ["(. (if on g h) 'r')", "(. (. (if on g h) 0) 'r')", "(. (if on a b) 'r')"]
    )
    def test_is_no_target(self, target):
        compile_error(self.TWO + f"(button b1 (move {target} (to 2) (duration 0)))")

    @pytest.mark.parametrize("target", ["(. (if true a b) 'r')", "(. (. (if true g h) 0) 'r')"])
    def test_one_known_when_compiling_is(self, target):
        page = live(self.TWO + f"(button b1 (move {target} (to 2) (duration 0)))")
        page.press("b1")
        assert page.values("a.r", "b.r") == [2, 1]


@rule("import-file-holds")
class TestFormsThatNoFileToImportHolds:
    @pytest.mark.parametrize("text", ["(+ 1 2)", "(foo 1)", "((fn x x) 1)", "(let ((k 1)) k)"])
    def test_an_expression(self, tmp_path, text):
        with pytest.raises(Exception, match="lib"):
            in_folder(tmp_path, {"lib.mtp": f"(real v const@1) {text}\n"}, "(import lib)\n")


@rule("motif-shapes")
class TestTheTypeOfAnOwnAttribute:
    @pytest.mark.parametrize("label", ["x", "y", "rotate", "scale-x", "shift-y"])
    def test_a_number_of_the_shape(self, label):
        src = f"(motif m () (as me) (circle c) (T v me.{label})) (scene s (m a ({label} 3)))"
        # The body of a motif is in the coordinates of its shape, whose position is [0 0] there.
        held = 0 if label in ("x", "y") else 3
        assert live(src.replace("T", "real"))["a.v"] == held
        compile_error(src.replace("T", "color"))


@rule("if-narrowing")
class TestTheOtherBranchOfAMembership:
    @pytest.mark.parametrize(
        ("type_", "holds"),
        [
            ("(real (>= 3))", True),
            ("(real (> 3))", False),
            ("(real (<= 3))", True),
            ("(real (< 3))", False),
            ("(real (>= 2) (<= 4))", False),
        ],
    )
    def test_has_the_range_that_is_left(self, type_, holds):
        src = f"(real k 1 (>= 0) (<= 9)) (real v (if (is k {type_}) 0 (/ 1 (- k 3))))"
        if holds:
            page = live(src)
            for k in (0, 2.5, 3, 3.5, 9):
                page["k"] = k
                assert page["v"] == (0 if (k >= 3) == (">" in type_) or k == 3 else 1 / (k - 3))
        else:
            compile_error(src)


@rule("like-copies")
class TestLikeARecord:
    def test_a_shape_and_a_shape_of_a_motif(self):
        page = live(
            "(record st (nonneg r 3)) (record look (color fill #'red') (real x 5))"
            " (motif m ((nonneg r 1)) (circle_ (r r)))"
            " (scene s (circle a (like look) (x 2)) (m d (like st)))"
        )
        assert page.values("a.fill", "a.x", "d.r") == ["#ff0000ff", 2, 3]


@rule("choice-types", "type-values")
class TestAChoiceTypeWithNoChoices:
    def test_holds_none_alone(self):
        page = live("(real k -1) (real|none v (one-of -1 -2) (>= 0)) (button b (jump v k))")
        assert page["v"] is None
        page.press("b")
        assert page["v"] is None

    def test_has_no_value_and_no_default(self):
        compile_error("(real v (one-of -1) (>= 0))")
        compile_error("(real|none v 3 (one-of -1) (>= 0))")


@rule("where-types-are-written")
class TestAValueWhereATypeIsExpected:
    @pytest.mark.parametrize(
        "src",
        [
            "(var v s.c)",
            "(func f ((s.c x)) x)",
            "(func f ((k x)) x)",
            "(bool b (is k k))",
            "(type t k)",
            "(interface t (k a))",
            "(real b (as k 1))",
            "(list[k] xs {1})",
            "(real|k x 1)",
        ],
    )
    def test_is_an_error(self, src):
        compile_error("(real k 1) (scene s (circle c)) " + src)


@rule("declare-before-use")
class TestATypeInItsOwnDeclaration:
    @pytest.mark.parametrize(
        "src",
        [
            "(interface inky (inky ink))",
            "(type a list[a])",
            "(motif m ((m a)) (circle c))",
            "(motif m ((list[m] a)) (circle c))",
            "(real k 0) (animation a ((a x)) (move k (to 1)))",
        ],
    )
    def test_is_an_error(self, src):
        compile_error(src)


@rule("modular-types", "form-types")
class TestAnAngleThatAFormStates:
    def test_a_number_is_no_angle_by_an_as(self):
        compile_error("(list[angle] xs {(as angle 361)})")
        accepted("(angle a 1) (angle b (as angle a))")

    def test_a_function_brings_its_result_into_the_interval(self):
        page = live("(func[angle] f ((real x)) x) (list[angle] xs {(f 361) (f -1)})")
        assert page["xs"] == [1, 359]


@rule("jumper-signatures")
class TestTheOptionsOfEachCopyOfASelect:
    def test_a_copy_with_none_is_an_error(self):
        src = "(int k 0) (foreach i RANGE (select @'s-{i}' k (foreach j i (opt j))))"
        accepted(src.replace("RANGE", "(range 1 4)"))
        compile_error(src.replace("RANGE", "4"))


@rule("exists-when")
class TestAShapeWhoseNameACopyBuilds:
    def test_exists_while_its_test_holds(self):
        page = live(
            "(bool on false) (scene s (foreach i 2 (circle|none @'c-{i}')) (exists-when c-1 on))"
        )
        assert (page.exists("c-0"), page.exists("c-1")) == (True, False)
        page["on"] = True
        assert page.exists("c-1")


@rule("modular-types")
class TestEveryPlaceThatReceivesAnAngle:
    """A container, a parameter and a result of a function bring a number into the interval."""

    BEFORE = (
        "(real k 361) (func[angle] f ((real x)) x) (func g ((angle a)) (unwrap a))"
        " (func h ((angle a X)) (unwrap a)) (func[angle|none] i ((real x)) (if (> x 0) x none))"
        " (motif m ((angle a)) (circle c) (real w (unwrap a))) (record r (angle a X))"
        " (scene s (m p (a X))) (angle b X) (real got 0)"
        " (animation t ((angle a)) (jump got (unwrap a)))"
        " (animation u ((angle a X)) (jump got (unwrap a))) "
    )

    @pytest.mark.parametrize("given", ["361", "k"])
    @pytest.mark.parametrize(
        "read",
        [
            "(unwrap b)",
            "(unwrap (f X))",
            "(g X)",
            "(unwrap (or? (i X) (f 0)))",
            "(unwrap ((fn ((angle a)) a) X))",
            "p.w",
            "(unwrap r.a)",
            "(let ((xs (map {X 5} (fn ((real x)) (unwrap (f x)))))) xs[0])",
        ],
    )
    def test_of_an_expression(self, read, given):
        # The default of a parameter is known when compiling, so h has the number itself.
        before = self.BEFORE.replace("(angle a X)) (unwrap", "(angle a 361)) (unwrap")
        before = before.replace("u ((angle a X))", "u ((angle a 361))")
        page = live((before + f"(real v {read}) (real d (h))").replace("X", given))
        assert page.values("v", "d") == [1, 1]
        if given == "k" and "5" not in read:
            page["k"] = -1
            assert page["v"] == (0 if "or?" in read else 359)

    @pytest.mark.parametrize("use", ["(t 361)", "(t k)", "(u)"])
    def test_of_an_animation(self, use):
        before = self.BEFORE.replace("X", "361")
        page = live(before + f"(button go {use})")
        page.press("go")
        assert page["got"] == 1


@rule("canvas-signature")
class TestAnEmptyListOfItems:
    def test_from_a_function(self):
        page = live(
            "(bool on true) (func[list[shape]|none] items ((bool b)) (if b {} none))"
            " (scene s (circle c))"
            " (func both () s.members) (canvas v (items true) (items on) (both))"
        )
        assert page.drawn("c")


class TestSourcesFoundByChangingOthers:
    """Sources that broke a rule and compiled, or stopped the compiler."""

    @pytest.mark.parametrize(
        ("rules", "src"),
        [
            (("form-template",), "((type-apply list) v {1 2})"),
            (("form-template",), "(scene b ((.) (polyline_)))"),
            (("mover-signatures",), "(scene s (real k-1 1) (circle c)) (button b s.k-1)"),
            (("foreach-count",), "(foreach v (+ (^ 10 149) 1))"),
            (
                ("foreach-bounded-length",),
                "(int n 3 (>= 0) (<= 1e149)) (foreach k n (real @'v-{k}' 0))",
            ),
            (("constraints",), "(int c 1 (>= (* [0 0] [1 2])))"),
            (
                ("writable-targets",),
                "(scene s (circle p)) (canvas v s (on-drag p (as at) (move at.x (to at.x))))",
            ),
            (("contexts",), "(scene s (text_ (font a)))"),
            (("contexts",), "(color v (line|none none))"),
            (("type-values",), "(record p (point|circle k))"),
            (("modular-types",), "((modular int 1/2 12) h 1)"),
            (("form-types",), "(real k 1) (real v (. (or? {[0 0]} {0 0}) 0))"),
            (("writable-targets",), "(scene s (circle c)) (button b (move c (to c)))"),
            (("none-for-known-arguments",), "(list v (range 0 1e149 (gap 1)))"),
            (("where-types-are-written",), "(real|none w (real|none none))"),
            (("contexts",), "(record p (foreach i 2 (colormap @'m{i}' {#'red'})))"),
            (("contexts",), "(import rand rand) (rand 1 2)"),
            (("name-lookup",), "(rand 1 2)"),
            (("form-types",), "(int|none k 1) (list[int] v (map {k 2} (fn ((int x)) (+ x 1))))"),
            (("form-types",), "(scene s (group g (defaults (dash #'red')) (circle c)))"),
            (("form-types",), "(real k 1) (real v (. (or? {[0 0]} 1) 0))"),
            (("form-types",), "(list[int] r (sum {}))"),
            (("declare-before-use",), "(foreach i 2 (real @'a{i}' 1)) (small|string b 1)"),
            (("declare-before-use",), "(scene s (foreach k 0 (circle c))) (real v c.r)"),
            (("declare-before-use",), "(int m 1) (animation go ((int v (go))) (jump m v))"),
            (("animation-signature",), "(real k 0) (animation a () (foreach i 1 (jump k i)))"),
            (("contexts",), "(record s (circle|none c (r 1)))"),
            (
                ("named-arguments-once",),
                "(scene s) (canvas v s (on-pointermove (as p) (as k) (move none)))",
            ),
            (("number-limit",), "(int m 1 (>= 1e400) (<= 3))"),
            (("writable-targets",), "(real k 0) (let ((e k)) (button b (jump e 2)))"),
            (("writable-targets",), "(let ((e #'red')) (button b (move e.r (to 1))))"),
            (("form-template",), "(func f ((real y)) ((fn ((real x)) () x) y))"),
            (("form-template",), "(real x 1) (foreach i 3 (movement @'v-{i}'))"),
            (
                ("form-template",),
                "(motif m ((func[real real] g (fn ((real x)) ()))) (circle_ (r (g 1))))"
                " (scene s (m a))",
            ),
            (
                ("contexts",),
                "(foreach i 2 (variant @'v{i}' () (circle_ (r (+ i 1))))) (button s (v1 b))",
            ),
            (("contexts",), "(scene s (foreach i 2 (circle @'c-{i}' (r (defaults i 1)))))"),
            (("contexts",), "(foreach j 2 (real|none @'x-{j}' ((rounds {}) j)))"),
            (("import-form",), "(let ((q 1)) (import math) (real x q))"),
            (
                ("where-types-are-written",),
                "(scene s (circle c)) (canvas v s (foreach i 2 (real @'a{i}' 1)))",
            ),
            (("contexts",), "(scene s (circle c)) (canvas v s (foreach i 2 (circle @'a{i}')))"),
            (("form-types",), "(string|none x (type-of 1) (one-of '0' '1'))"),
            (
                ("form-types",),
                "(foreach i 3 (string|none @'x-{i}' (type-of i) (one-of '0' '1')))",
            ),
            (("function-types",), "(interface long (int length)) (var p long {fmt [3 4]})"),
            (("function-types",), "(interface long (int length)) (var p long {'a' {1 sin}})"),
            (("form-types",), "(import rand rand) (real v (()))"),
            (("form-types",), "(import rand rand) (real v (() 1))"),
            (("form-template",), "(formula f $'\\term{a}{x}' (term))"),
            (("form-template",), "(formula f $'\\term{a}{x}' (let ((q 1)) (term)))"),
            (("modular-types",), "((modular int 0 12) h 3) ((modular int 0 12) v (+ h 1.5))"),
            (
                ("modular-types",),
                "(real k 1) ((modular int 0 12) h 3) ((modular int 0 12) v (- h k))",
            ),
            (("slider-and-dial",), "(int n 0) (slider s n (from 0) (to 1) (step 0.25))"),
            (("slider-and-dial",), "((modular int 0 12) n 0) (dial s n (step 0.5))"),
            (("slider-and-dial",), "(int n 0) (number-field s n (step 1/2))"),
            (
                ("slider-and-dial",),
                "(real n 0) (int m 0) (range-slider s n m (from 0) (to 9) (step 0.5))",
            ),
            (
                ("canvas-view-box",),
                "(scene s (circle c)) (canvas v (x 0) (y 0) (width 0) (height 1) s)",
            ),
            (
                ("canvas-view-box",),
                "(scene s (circle c)) (canvas v (x 0) (y 0) (width 2) (height -1) s)",
            ),
            (("import-form",), "(let ((q 1)) (let ((p 2)) (import math gcd)))"),
            (
                ("named-arguments-once",),
                "(scene s (group g (defaults (fill #'red') (fill #'blue')) (circle c)))",
            ),
            (
                ("named-arguments-once",),
                "(real k 0) (button b (in-order (defaults (duration 1) (duration 2)) (jump k 1)))",
            ),
            (("writable-targets",), "(point p [1 2]) (button b (jump p[4] 7))"),
            (("writable-targets",), "(list[point] ps {[1 2] [3 4]}) (button b (jump ps[1][-3] 7))"),
            (("declare-before-use",), "(scene s (foreach k -1 (circle c))) (real v c.r)"),
            (("declare-before-use",), "(real v (if true 1 (scene s (circle f)))) (real w f.r)"),
            (("declare-before-use",), "(real v (if true 1 (circle f))) (real w f.r)"),
            (("form-types",), "(real k 1) (real v (. (or? {[0 0]} 'a') 0))"),
            (("form-types",), "(int k 1) (real v (. (if (> k 2) 'a' {1}) 0))"),
            (("form-types",), "(string v (. 'abc' 0))"),
        ],
    )
    def test_is_refused(self, rules, src):
        with pytest.raises((CompileError, ParseError)) as found:
            compile_source(src)
        assert set(rules) & set(found.value.rules), str(found.value)

    def test_none_among_the_items_of_a_map(self):
        page = live("(int|none k 1) (list[int|none] v (map {k 2} (fn ((int x)) (+ x 1))))")
        page["k"] = None
        assert page["v"] == [None, 3]

    def test_a_list_that_holds_a_movement(self):
        page = live(
            "(real k 0) (int i 0) (list v {1 (in-order (wait 0.5) (wait 1))})"
            " (list[movement] ms {(move k (to 1) (duration 2)) (jump k 5)}) (button b ms[1])"
        )
        page.press("b")
        assert page["k"] == 5

    def test_more_places_than_a_real_has(self):
        page = live("(int n 2) (real v (places 0.123456 (^ 2 60))) (real w (places 0.123456 n))")
        assert page.values("v", "w") == [0.123456, 0.12]
        page["n"] = 2**50
        assert page["w"] == 0.123456

    def test_a_parameter_with_conditions_and_no_default(self):
        page = live(
            "(int m 3) (animation go ((int v (>= 0))) (jump m v)) (button b (go))"
            " (func f ((int v (>= 0))) v) (int w (f))"
        )
        page.press("b")
        assert page.values("m", "w") == [0, 0]

    def test_an_interface_that_names_the_type_of_a_control(self):
        accepted("(interface long (slider length)) (func n ((long o)) 1)")

    def test_a_foreach_in_a_foreach_of_a_movement_group(self):
        page = live(
            "(real x 9) (button b (in-order"
            " (foreach i 2 (foreach j 2 (move x (to (+ (* 10 i) j)) (duration 1))))))"
        )
        page.press("b")
        seen = []
        for _ in range(4):
            page.wait(1)
            seen.append(page["x"])
        assert seen == pytest.approx([0, 1, 10, 11])

    def test_members_around_a_foreach_in_a_foreach(self):
        page = live(
            "(real x 9) (button b (in-order (foreach i 2"
            " (move x (to -1) (duration 1)) (foreach i 2 (move x (to i) (duration 1))))))"
        )
        page.press("b")
        seen = []
        for _ in range(6):
            page.wait(1)
            seen.append(page["x"])
        assert seen == pytest.approx([-1, 0, 1, -1, 0, 1])

    def test_an_animation_named_by_a_string(self):
        page = live(
            "(scene s (circle p (r 1))) (animation (name 'v') ((circle q)) (move q.r (to 2)))"
            " (button b (v p))"
        )
        page.press("b")
        assert page["p.r"] == 2

    def test_a_movement_to_a_coordinate_of_an_item(self):
        page = live("(list[point] ps {[1 2] [3 4]}) (button b (jump ps[1][-1] 7))")
        page.press("b")
        assert page["ps"] == [[1, 2], [3, 7]]


@rule("if-narrowing")
class TestBranchesThatNeverRun:
    """The prover checks nothing in a branch that never runs, so it may hold any text."""

    def test_a_movement(self):
        page = live("(int m 1 (>= 0) (<= 9)) (button b (if (> m 20) (jump m button) (jump m 5)))")
        page.press("b")
        assert page["m"] == 5

    def test_an_expression(self):
        page = live("(int m 1 (>= 0) (<= 9)) (int k (if (> m 20) button (+ m 1)))")
        page["m"] = 6
        assert page["k"] == 7

    def test_a_branch_inside_a_branch_of_a_function(self):
        page = live(
            "(func[int] f ((int m)) (if (<= m 0) 0 (if (<= m 0) real 5))) (int m 3) (int a (f m))"
        )
        assert page["a"] == 5
        page["m"] = -1
        assert page["a"] == 0


@rule("interfaces", "mtpc-values")
class TestValuesOfAnInterface:
    """A value of an interface may be an object or not, so it is written with its type when it is
    not, and read as one."""

    @pytest.mark.parametrize(
        ("declared", "read", "expected"),
        [
            ("(var p positioned [0 7])", "p.y", 7),
            ("(interface red (real r)) (var p red #'red')", "p.r", 1),
            ("(interface long (int length)) (var p long 'abc')", "p.length", 3),
            ("(interface long (int length)) (var p long {[1 2] [3 4]})", "p.length", 2),
            ("(interface long (int length)) (var p long {'a' {1 2.5} true})", "p.length", 3),
            ("(interface im (real re)) (var p im 3+4i)", "p.re", 3),
            ("(motif m ((positioned p [1 2])) (circle_ (x p.x))) (scene s (m a))", "a.p.x", 1),
        ],
    )
    def test_a_value_that_is_no_object(self, declared, read, expected):
        assert live(f"{declared} (real v {read})")["v"] == expected

    def test_a_list_of_points_and_shapes(self):
        page = live(
            "(scene s (circle c (x 4))) (list[positioned] ps {[0 7] c}) (int i 0)"
            " (real v (or? (. ps[i] 'x') -1))"
        )
        assert page["v"] == 0
        page["i"] = 1
        assert page["v"] == 4
        page["c.x"] = 6
        assert page["v"] == 6

    def test_a_movement_to_another_value(self):
        page = live("(var p positioned [0 7]) (real v p.y) (button b (jump p [3 4]))")
        page.press("b")
        assert page["v"] == 4


@rule("import-files", "source-text")
def test_an_imported_file_that_is_not_utf_8(tmp_path):
    (tmp_path / "lib.mtp").write_bytes(b"(real a const@1) ; \xff\xfe")
    with pytest.raises(CompileError) as found:
        compile_source("(import lib) (real x lib.a)", path=tmp_path / "figure.mtp")
    assert "source-text" in found.value.rules


@rule("math-file")
def test_binomial_gives_the_number_of_choices():
    page = live(
        "(import math) (int n 5 (>= 0)) (int k 2 (>= 0)) (int v (math.binomial n k))"
        " (int w (math.binomial 120 2))"
    )
    assert page["w"] == 7140
    for n in (0, 1, 2, 5, 13, 60, 200, 501, 1000):
        for k in {0, 1, 2, 7, n // 2, max(n - 1, 0), n, n + 1}:
            page["n"], page["k"] = n, k
            assert page["v"] == min(math.comb(n, k), 10**150), (n, k)


@rule("membership", "known-condition-takes-one-branch")
class TestAKnownTestShowsTheTypeOfAName:
    @pytest.mark.parametrize(
        ("source", "w"),
        [
            ("(ratio|string v 1/3) (real w (if (is v ratio) (* v 1.5) 0))", 0.5),
            ("(ratio|string v const@1/3) (real w (if (is v ratio) (* v 1.5) 0))", 0.5),
            ("(int|string v const@'ab') (int w (if (is v int) v v.length))", 2),
            ("(int|string v const@7) (int w (if (is v int) v v.length))", 7),
            ("(int|string v const@7) (int w (if (not (is v string)) (+ v 1) v.length))", 8),
            ("(real|string v const@4) (real w (if (and (is v real) (> v 0)) (/ 1 v) 0))", 0.25),
        ],
    )
    def test_the_branch_taken_has_the_narrowed_type(self, source, w):
        assert live(source)["w"] == w

    def test_the_other_branch_is_not_checked(self):
        assert (
            live(
                "(int|string v const@7) (int w (if (is v int) v (nosuch v)))".replace(
                    "(nosuch v)", "(+ v 'a')"
                )
            )["w"]
            == 7
        )


@rule("modular-types", "slider-and-dial")
@pytest.mark.parametrize(
    "src",
    [
        "((modular int 0 12) h 3) ((modular int 0 12) v (+ h 14))",
        "(angle h 3) (angle v (+ h 1.5 1/3))",
        "(int n 0) (slider s n (from 0) (to 6) (step 2.0))",
        "(real n 0) (slider s n (from 0) (to 1) (step 0.25))",
    ],
)
def test_the_nearest_sources_that_keep_these_rules(src):
    accepted(src)


@rule("form-types", "motif-and-variant-types")
class TestAnAttributeOfOneOfTwoShapes:
    BOTH = (
        "(variant red ((nonneg k 2)) (circle_ (r k)))"
        " (variant blue ((nonneg k 3)) (rect_ (width k)))"
        " (bool on true) (scene s (red a) (blue b) (rect c)) "
    )

    def test_a_parameter_that_both_variants_have(self):
        page = live(self.BOTH + "(real v (. (if on a b) 'k'))")
        assert page["v"] == 2
        page["on"] = False
        assert page["v"] == 3

    @pytest.mark.parametrize(
        "read", ["(. (if on a c) 'k')", "(. (if on a b) 'width')", "(. (if on b a) 'width')"]
    )
    def test_an_attribute_that_one_of_them_lacks(self, read):
        compile_error(self.BOTH + f"(real v {read})")


@rule("signature-letters")
class TestTheRangeOfTheItemsOfJoinedLists:
    LISTS = "(list[(real (>= 0) (<= 1))] xs {1}) (list[(real (>= 2) (<= 3))] ys {2}) "

    def test_it_holds_the_items_of_both(self):
        accepted(self.LISTS + "(list[(real (>= 0) (<= 3))] v (joined xs ys))")

    @pytest.mark.parametrize("t", ["(real (>= 0) (<= 2))", "(real (>= 1) (<= 3))"])
    def test_and_no_less(self, t):
        compile_error(self.LISTS + f"(list[{t}] v (joined xs ys))")


@rule("form-types")
def test_a_seed_is_not_called():
    with pytest.raises(CompileError) as found:
        compile_source("(import rand seed) (real v (seed 1))")
    assert "form-types" in found.value.rules


@rule("like-copies")
class TestTheStringOfACopiedText:
    def test_a_text_with_no_string_takes_the_one_that_it_is_like(self):
        page = live("(scene s (text a 'one' (x 1)) (text b (like a)))")
        assert page.values("b.value", "b.x") == ["one", 1]

    def test_a_text_with_a_string_of_its_own_keeps_it(self):
        page = live("(scene s (text a 'one' (x 1)) (text b 'two' (like a) (y 3)))")
        assert page.values("b.value", "b.x", "b.y") == ["two", 1, 3]
