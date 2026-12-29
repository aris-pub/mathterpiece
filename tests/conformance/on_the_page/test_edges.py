"""The cases at the edges of rules of docs/spec/evaluation.md, well-formedness.md, scene.md and
page-interface.md: an end of a range, the smallest number of copies, two values that are equal."""

import itertools
import json
from fractions import Fraction

import pytest

from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write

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
        [((-1, 3), -6, 6), ((0, 3), 2, 6), ((-3, 0), -6, -2), ((-3, 3), -6, 6), ((2, 3), 2, 3)],
    )
    def test_of_a_division_by_an_int_that_may_be_0(self, divisor, low, high):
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
        accepted(f"(real j const@3) (foreach i {count} (real @'v-{{j}}' i))")

    def test_two_copies_that_declare_one_name(self):
        compile_error("(real j const@3) (foreach i 2 (real @'v-{j}' i))")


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
