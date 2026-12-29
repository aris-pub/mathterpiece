"""What the page does by the rules on calls, functions, names and imports (docs/spec/evaluation.md,
builtins.md, core.md, scope.md, imports.md, grammar.md, lexical.md and binding-time.md)."""

import math

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule


@rule("arguments-before-call")
class TestArgumentsBeforeCall:
    def test_an_argument_that_the_body_does_not_read_is_evaluated(self):
        page = live(
            "(real k 1) (func first-of ((real x) (real y)) x)"
            " (real|none v (first-of 7 (/ 1 k))) (real|none w (first-of 7 k))"
        )
        assert page.values("v", "w") == [7, 7]
        page["k"] = 0
        # The second argument is none, so the call is none, though its body reads only the first.
        assert page.values("v", "w") == [None, 7]

    def test_a_special_form_evaluates_only_some_parts(self):
        page = live("(real k 0) (real v (if (= k 0) 7 (or? (/ 1 k) 0)))")
        assert page["v"] == 7


@rule("no-none-in-combined-lists")
class TestNoNoneInCombinedLists:
    @pytest.mark.parametrize(
        ("call", "with_it", "without"),
        [
            ("(sum xs)", 6.5, 4),
            ("(count xs (fn x (> x 1)))", 2, 1),
            ("(or? (max xs) 0)", 4, 4),
            ("(reduce xs 0 (fn (a x) (+ a (* 2 x))))", 13, 8),
        ],
    )
    def test_somes_leaves_the_items_that_are_none_out_first(self, call, with_it, without):
        page = live(f"(real k 0.4) (list[real] xs (somes {{(/ 1 k) 4}})) (real v {call})")
        assert page["v"] == with_it
        page["k"] = 0
        assert page["v"] == without

    def test_a_list_function_that_combines_nothing_keeps_none(self):
        page = live("(real k 0) (list[real|none] xs (map {k 1} (fn x (/ 1 x)))) (int n xs.length)")
        assert page.values("xs", "n") == [[None, 1], 2]


@rule("keys-without-none")
class TestKeysWithoutNone:
    def test_the_items_by_their_keys(self):
        page = live(
            "(real k 3) (real a (min {k -1 2} (key (fn x (abs x)))))"
            " (real b (max {k -1 2} (key (fn x (* x x)))))"
            " (list[real] c (distinct {k -3 2} (key (fn x (abs x)))))"
        )
        assert page.values("a", "b", "c") == [-1, 3, [3, 2]]
        page["k"] = 0.5
        assert page.values("a", "b", "c") == [0.5, 2, [0.5, -3, 2]]


@rule("list-function-parameter-ranges")
class TestListFunctionParameterRanges:
    @pytest.mark.parametrize(
        ("listed", "f", "values"),
        [
            # sqrt evaluates to none below 0, and 1/x at 0, so these compile only by the range.
            ("(map {k 4 9} (fn x (sqrt x)))", None, {0: [0, 2, 3], 16: [4, 2, 3]}),
            ("(map (map {k 1} (fn x (+ x 1))) (fn x (/ 1 x)))", None, {0: [1, 0.5], 1: [0.5, 0.5]}),
            ("{(reduce {k 1} 1 (fn (a x) (+ a (sqrt x))))}", None, {4: [4], 0: [2]}),
        ],
    )
    def test_the_function_is_never_none_on_the_items(self, listed, f, values):
        page = live(f"(real k 1 (>= 0)) (list[real] v {listed})")
        for k, expected in values.items():
            page["k"] = k
            assert page["v"] == expected
        page["k"] = -5
        assert None not in page["v"]


@rule("random-not-in-function")
class TestRandomNotInFunction:
    def test_a_function_that_takes_a_random_value(self):
        page = live(
            "(import rand rand next-seed) (rand-seed s 3) (func twice ((real x)) (* 2 x))"
            " (real v (twice (rand 1 2))) (button b (jump s (next-seed s)))"
        )
        seen = {page["v"]}
        for _ in range(5):
            page.press("b")
            seen.add(page["v"])
        assert len(seen) == 6 and all(2 <= v < 4 for v in seen)


@rule("call-depth-proof")
class TestCallDepthProof:
    DOWN = " (func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))"

    def test_the_deepest_call_that_is_accepted_runs(self):
        page = live("(int n 3 (>= 0) (<= 255))" + self.DOWN + " (int d (down n))")
        for n in (0, 3, 254, 255):
            page["n"] = n
            assert page["d"] == n
        compile_error("(int n 3 (>= 0) (<= 256))" + self.DOWN + " (int d (down n))")


@rule("animation-step")
class TestAnimationStep:
    def test_a_group_in_a_group_plays_its_own_rounds_and_takes_no_outer_defaults(self):
        page = live(
            "(real k 0) (real j 0) (stepper st (in-order (defaults (duration 1))"
            " (move k (to 1))"
            " (in-order (rounds 2) (move k (to 5) (duration 0.5)) (move j (to 3)) (wait 0.5))"
            " (move k (to 9))))"
        )
        page.press("st", "dot-2")
        page.wait(0.25)
        assert page["k"] == pytest.approx(3)
        page.wait(0.3)
        # The move of j has no duration of its own, and the 1 of the outer group is not for it.
        assert page["j"] == 3
        page.wait(1.4)
        assert page.values("k", "j") == [5, 3]
        assert page["st.step"] == 2


@rule("declare-before-use")
class TestDeclareBeforeUse:
    def test_a_name_refers_to_the_declaration_before_it(self):
        page = live(
            "(real k 1) (func f ((real x)) (+ x k)) (motif m ((real k 5)) (circle c (r (max 0 k))))"
            " (scene s (m a)) (real v (f 10)) (foreach i 3 (real @'q-{i}' (+ k i)))"
            " (real w q-2)"
        )
        assert page.values("v", "a.c.r") == [11, 5]
        page["k"] = 2
        assert page.values("v", "a.c.r", "w") == [12, 5, 4]


@rule("one-declaration-per-scope")
class TestOneDeclarationPerScope:
    def test_the_same_name_in_two_scopes_is_two_things(self):
        page = live(
            "(real x 1) (func f ((real x)) (* 10 x)) (real a (let ((x 7)) x))"
            " (record p (real x 3)) (record q (real x 4)) (real b (+ x (f 2) p.x q.x))"
        )
        assert page.values("a", "b") == [7, 28]
        page["p.x"] = 30
        assert page["b"] == 55


@rule("what-reads-what")
class TestWhatReadsWhat:
    def test_a_view_a_control_and_a_listener_read_the_scene_and_the_controls(self):
        page = live(
            "(bool on true) (real k 1) (scene s (circle c (r 2))) (slider z k (from 0) (to 9)"
            " (active on))"
            " (readout r f'{z.active} {c.r:.0f}') (button b (jump k 5) (active z.active))"
            " (canvas v s (on-click c (jump k 7) (active (not z.active))))"
        )
        assert page.text("r") == "true 2"
        page.click("c")
        assert page["k"] == 1
        page.press("b")
        assert page["k"] == 5
        page["on"] = False
        assert page.text("r") == "false 2"
        page.click("c")
        assert page["k"] == 7


@rule("keywords")
class TestKeywords:
    def test_a_word_with_a_keyword_in_it_is_a_name(self):
        page = live("(real iff 1) (real let-go 2) (real scene-1 3) (real v (+ iff let-go scene-1))")
        assert page["v"] == 6

    def test_a_keyword_as_the_label_of_an_attribute(self):
        page = live(
            "(scene s (line l (from [1 2]) (to [3 4]))) (point p l.to) (color c #'red')"
            " (real v c.r)"
        )
        assert page.values("p", "v") == [[3, 4], 1]


@rule("import-declares-names")
@rule("import-checks-whole-file")
class TestImports:
    def test_the_names_of_a_file_work_from_the_import_on(self, tmp_path):
        (tmp_path / "lib.mtp").write_text("(real base const@10)\n(func up ((real x)) (+ x base))\n")
        main = tmp_path / "main.mtp"
        page = live("(import lib up) (real k 1) (real v (up k))", main)
        page["k"] = 5
        assert page["v"] == 15
        compile_error("(real k 1) (real v (up k)) (import lib up)", main)

    def test_an_error_in_a_part_of_the_file_that_nothing_uses(self, tmp_path):
        (tmp_path / "lib.mtp").write_text(
            "(func up ((real x)) x)\n(func bad ((real x)) (+ x 'a'))\n"
        )
        compile_error("(import lib up) (real v (up 1))", tmp_path / "main.mtp")


@rule("forms-with-no-name")
class TestFormsWithNoName:
    def test_their_second_item_is_their_first_argument(self):
        page = live(
            "(real k 1) (scene s (circle c)) (canvas v s (on-click c (jump k (+ k 1))))"
            " (list[real] xs (let ((a 2)) {a a})) (button b (move k (to 9)))"
        )
        page.click("c")
        assert page.values("k", "xs") == [2, [2, 2]]
        page.press("b")
        assert page["k"] == 9


@rule("form-template")
@rule("named-arguments-once")
class TestFormTemplate:
    def test_each_part_of_a_form_sets_what_its_signature_states(self):
        page = live(
            "(real k 1 doc@'a number' (>= 0) (<= 3)) (scene s (text t 'hi' (pos [1 2])"
            " doc@'d')) (slider z k (from 0) (to 3) (step 1) (label 'k')) (canvas v s)"
        )
        page["k"] = 8
        assert page.values("k", "t.value", "t.x", "t.y", "z.from", "z.to", "z.label") == [
            3,
            "hi",
            1,
            2,
            0,
            3,
            "k",
        ]


@rule("contexts")
class TestContexts:
    def test_each_body_holds_its_items(self):
        page = live(
            "(record p (real a 1) (record q (real b 2))) (palette c (red #'ff0000'))"
            " (scene s (real w 4) (group g (circle x) (row r (rect y) (rect z))) (circle|none o)"
            " (exists-when o (> w 3))) (real v (+ p.a p.q.b w)) (color d c.red)"
        )
        assert page.values("v", "d") == [7, "#ff0000ff"]
        assert page.exists("o")
        page["s.w"] = 1
        assert not page.exists("o")


@rule("top-level-forms")
def test_a_source_with_no_forms_and_one_of_many():
    live("; only a comment\n")
    assert live("(real a 1)(real b 2) ; and\n\n(real c (+ a b))")["c"] == 3


@rule("builtin-known-lengths")
@pytest.mark.parametrize(
    ("call", "f"),
    [
        ("(map {k 1 2} (fn x (* 2 x)))", lambda k: [2 * k, 2, 4]),
        ("(sorted {k 1 2} (fn x x))", lambda k: sorted([k, 1, 2])),
        ("(reversed {k 1 2})", lambda k: [2, 1, k]),
        ("(range 0 3)", lambda k: [0, 1, 2]),
        ("(+ {k 1} {1 k})", lambda k: [k + 1, 1 + k]),
        ("(* k {1 2})", lambda k: [k, 2 * k]),
        ("(joined {k} {1 2} {k})", lambda k: [k, 1, 2, k]),
        ("(repeated k 2)", lambda k: [k, k]),
        ("(slice {k 1 2 3} 0 2)", lambda k: [k, 1]),
    ],
)
def test_a_list_of_known_length_and_its_items(call, f):
    """The last item is read into a real, which holds no none, so the length is known."""
    n = len(f(1.0))
    page = live(f"(real k 1) (list[real] xs {call}) (real last (. {call} {n - 1}))")
    for k in (1, -7.5, 0, 1e6):
        page["k"] = k
        assert page["xs"] == f(k) and page["last"] == f(k)[-1]
    compile_error(f"(real k 1) (real past (. {call} {n}))")


def test_the_helper_reads_what_the_page_holds():
    assert math.isclose(live("(real v (sqrt 2))")["v"], math.sqrt(2))
