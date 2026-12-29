"""Tests of docs/spec/grammar.md, written from the spec alone."""

import pytest

from mathterpiece.errors import CompileError

from ..live import live
from ..support import compile_error, rejected

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


SCENE = "(bool on true) (scene s (circle c) (circle d)) "


@rule("body-let-foreach")
class TestLetAndForeachInACanvas:
    @pytest.mark.parametrize(
        "item",
        [
            "(let ((q 1)) d)",
            "(let ((q d)) q)",
            "(foreach i 2 (when (= i 0) d))",
            "(foreach w {d} w)",
        ],
    )
    @fault(1, "a shape in a let or a foreach of the body of a canvas is not drawn")
    def test_the_items_are_drawn(self, item):
        assert live(f"{SCENE} (canvas v {item})").drawn("d")

    @pytest.mark.parametrize("item", ["d", "(when on d)", "{d}"])
    def test_the_same_item_outside_a_let_is_drawn(self, item):
        page = live(f"{SCENE} (canvas v {item})")
        assert (page.drawn("c"), page.drawn("d")) == (False, True)


@rule("body-let-foreach")
class TestLetAndForeachInOtherBodies:
    @pytest.mark.parametrize(
        "src, name, held",
        [
            ("(real k 1) (button b (jump k 9) (foreach i {7 3 5} (<= k i)))", "k", 3),
            ("(real k 1) (button b (in-order (foreach i 3 (jump k (+ k i)))))", "k", 4),
            (
                "(scene s (group g (defaults (let ((q 3)) (stroke-width q))) (circle c)))"
                " (button b (jump c.r 2))",
                "c.stroke-width",
                3,
            ),
            (
                "(real k 1) (formula f $'x' (foreach i 2 (real @'q-{i}' (+ k i))))"
                " (button b (jump k 5))",
                "f.q-1",
                6,
            ),
        ],
    )
    def test_the_items_take_their_place(self, src, name, held):
        page = live(src)
        page.press("b")
        assert page[name] == held

    def test_a_foreach_of_listeners(self):
        page = live(
            "(real k 1) (scene s (circle c))"
            " (canvas v s (foreach i 2 (on-click c (jump k (+ k 1)))))"
        )
        page.click("c")
        assert page["k"] == 3


@rule("body-let-foreach", "type-notation")
class TestTypesOfAForeach:
    TYPES = "(foreach i 2 (type @'t-{i}' real)) "

    def test_such_a_type_in_an_expression_and_in_a_parameter(self):
        src = self.TYPES + "(func f ((t-1 x)) (+ x (as t-1 3))) (real j (f 1))"
        assert live(src)["j"] == 4

    def test_a_variable_of_such_a_type(self):
        assert live(self.TYPES + "(t-1 k 2)")["k"] == 2

    def test_a_read_of_a_variable_of_such_a_type(self):
        assert live(self.TYPES + "(t-1 k 2) (real j k)")["j"] == 2

    def test_an_interface_of_a_foreach(self):
        src = "(foreach i 2 (interface @'g-{i}' (real x))) (record r (real x 4))"
        assert live(src + "(var v g-1 r) (real j v.x)")["j"] == 4


@rule("body-let-foreach", "type-notation")
class TestWhereATypeOfAForeachIsUsed:
    TYPES = "(foreach w {'a' 'b'} (type @'{w}' (modular int 0 5))) "

    @pytest.mark.parametrize(
        "src, name, held",
        [
            ("(a k 7)", "k", 2),
            ("(a k const@7) (int j (unwrap k))", "j", 2),
            ("(record r (b q 7))", "r.q", 2),
            ("(a|none k)", "k", None),
            ("(foreach i 2 (a @'k-{i}' (+ i 5)))", "k-1", 1),
            ("(motif m ((a p 7)) (circle c)) (scene s (m x))", "x.p", 2),
        ],
    )
    def test_a_declaration(self, src, name, held):
        assert live(self.TYPES + src)[name] == held

    @pytest.mark.parametrize(
        "src", ["(a k 'x')", "(c k 1)", "(a k 1) (a k 2)", "(real j a)", "(a k 1.5)"]
    )
    def test_a_source_that_breaks_another_rule(self, src):
        with pytest.raises(CompileError):
            live(self.TYPES + src)


@rule("contexts")
class TestExistsWhenOutsideItsBodies:
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle|none c)) (exists-when c true)",
            "(real x 1) (exists-when x true)",
            "(record r (real x 1) (exists-when x true))",
        ],
    )
    @fault(36, "an exists-when is accepted at the top level and in a record")
    def test_it_is_refused(self, src):
        compile_error(src)


@rule("form-template")
class TestPositionalArgumentsOfAMotif:
    @pytest.mark.parametrize("item", ["3", "'x'", "none", "1 2", "(q 1) 3"])
    @fault(24, "a value that is no argument of a motif is accepted and has no effect")
    def test_a_value_that_the_motif_does_not_take(self, item):
        compile_error(f"(motif m ((real q 1)) (circle c)) (scene s (m a {item}))")

    @fault(24, "a value that is no argument of a variant is accepted and has no effect")
    def test_a_value_that_the_variant_does_not_take(self):
        compile_error("(variant v ((real q)) (circle_ (x q))) (scene s (v a 3))")


@rule("named-arguments-once")
class TestAParameterGivenTwice:
    @fault(24, "a parameter of a motif may be given twice, and the last value is used")
    def test_a_parameter_of_a_motif(self):
        compile_error("(motif m ((real q 1)) (circle c)) (scene s (m a (q 1) (q 2)))")


@rule("named-arguments-first", "form-template")
class TestNamedArgumentsOfACall:
    @pytest.mark.parametrize(
        "src",
        [
            "(list[real] a (range 0 (gap 1) 5))",
            "(list[real] a (range (num 3) 0 1))",
            "(int|none a (min (key (fn x x)) {1 2}))",
            "(list[int] a (distinct (key (fn x x)) {1 2}))",
            "(import rand rand) (rand-seed q 1) (real a (rand (seed q) 0 1))",
        ],
    )
    @fault(26, "a named argument before a positional argument of a built-in function is accepted")
    def test_a_named_argument_before_a_positional_one(self, src):
        compile_error(src)


@rule("docstrings")
class TestDocstrings:
    @pytest.mark.parametrize(
        "src",
        [
            "(type t real doc@'d' (>= 0)) (t k 1)",
            "(interface i doc@'d' (real x)) (real k 1)",
        ],
    )
    @fault(27, "a docstring before the body of a type or an interface is refused")
    def test_a_docstring_before_the_body(self, src):
        assert live(src)["k"] == 1

    @fault(27, "a docstring after the conditions of a type is accepted")
    def test_a_docstring_after_the_body(self):
        rejected("(type t real (>= 0) doc@'d')")

    @pytest.mark.parametrize(
        "src",
        [
            "(record r (real a 1) doc@'d')",
            "(colormap m doc@'d' {#'red'})",
            "(foreach i 2 doc@'d' (real @'a-{i}' 1))",
        ],
    )
    def test_a_docstring_in_another_place(self, src):
        rejected(src)


@rule("adjacent-items", "name-brackets")
class TestItemsNextToEachOther:
    def test_a_form_needs_no_whitespace_around_it(self):
        page = live("(real a(+ 1 2))(list[int] c {1(+ 1 1)3})(point d [1(- 2)])")
        assert page.values("a", "c", "d") == [3, [1, 2, 3], [1, -2]]

    def test_brackets_after_brackets(self):
        assert live("(int b {{1 2} {3 4}}[1][0])")["b"] == 3


@rule("unnamed-head")
class TestUnnamedHeads:
    def test_a_shape_with_no_name_that_may_not_exist(self):
        src = """(scene s (group g (circle_ (r 1)) (circle none (r 2)) (circle|none_ (r 3))
            (circle|none none (r 4)))) (list[real|none] l g.r)"""
        assert live(src)["l"] == [1, 2, 3, 4]
