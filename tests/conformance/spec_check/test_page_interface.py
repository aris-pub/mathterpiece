"""Rules of docs/spec/page-interface.md, checked from the text of the spec alone."""

import pytest

from ..live import live
from ..support import compile_error, raw_mtpc

rule = pytest.mark.rule

SCENE = "(bool f false) (scene s (group g (circle a) (circle b (r 3))) (circle c)) "


def drawn(src: str) -> str:
    """The circles that the canvas of a figure draws."""
    page = live(SCENE + src)
    return "".join(n for n in "abc" if page.drawn(n))


@rule("canvas-signature")
class TestTheItemsOfACanvas:
    @pytest.mark.parametrize(
        ("items", "shapes"),
        [
            ("s", "abc"),
            ("g", "ab"),
            ("a c", "ac"),
            ("{a c}", "ac"),
            ("g.members", "ab"),
            ("g[1] c", "bc"),
            ("(if f g c)", "c"),
            ("(if f g none) b", "b"),
            ("(reversed {a c})", "ac"),
            ("(or? (if f a none) b)", "b"),
            ("(as shape a)", "a"),
        ],
    )
    def test_an_expression(self, items, shapes):
        assert drawn(f"(canvas v {items})") == shapes

    @pytest.mark.parametrize(
        ("items", "shapes"),
        [
            ("(foreach q {a c} q)", "ac"),
            ("(foreach i 2 g[i])", "ab"),
            ("(let ((q a)) q)", "a"),
            ("a (foreach q {b c} q)", "abc"),
            ("(foreach q g.members (when (> q.r 2) q))", "b"),
            (
                "(let ((q {a}) (j 1)) q (foreach i 2 (if (= i j) g[i] none)))",
                "ab",
            ),
        ],
    )
    def test_a_let_or_a_foreach(self, items, shapes):
        assert drawn(f"(canvas v {items})") == shapes

    def test_a_foreach_with_a_count_known_only_while_drawing(self):
        page = live(
            f"(int n 1 (>= 0) (<= 2)) (int k 9) {SCENE} (list[circle] xs {{a c b}})"
            "(canvas v (foreach i n g[i]) (foreach i n (on-click g[i] (jump k i))))"
        )
        assert [page.drawn(x) for x in "abc"] == [True, False, False]
        page["n"] = 2
        assert [page.drawn(x) for x in "abc"] == [True, True, False]
        page.click("b")
        assert page["k"] == 1
        page["n"] = 1
        page.wait(0.1)
        page["n"] = 0
        assert [page.drawn(x) for x in "abc"] == [False, False, False]


@rule("foreach-bounded-length", "mtpc-exists", "mtpc-movements", "with-lag-signature")
class TestTheCopiesOfAForeachThatMayNotExist:
    """A listener and a member of a movement group that such a foreach makes."""

    CLICKS = (
        "(int n 1 (>= 0) (<= 2)) (int k 9) (scene s (group g (circle a) (circle b)))"
        "(canvas v s (foreach i n (on-click g[i] (jump k i))))"
    )

    def test_a_listener_acts_while_its_copy_exists(self):
        page = live(self.CLICKS)
        page.click("b")
        assert page["k"] == 9
        page.click("a")
        assert page["k"] == 0
        page["n"] = 2
        page.click("b")
        assert page["k"] == 1

    @pytest.mark.parametrize("kind", ["on-ready", "on-live", "on-click a"])
    def test_the_entry_of_a_listener_has_an_exists(self, kind):
        doc = raw_mtpc(
            "(int n 1 (>= 0) (<= 2)) (int k 0) (scene s (circle a))"
            f"(canvas v s (foreach i n ({kind} (jump k i))))"
        )
        made = [o for o in doc["objects"] if o["kind"] == kind.split()[0]]
        assert [set(o["exists"]) for o in made] == [{"type", "bound"}] * 2

    @pytest.mark.parametrize("n, k", [(0, 5), (1, 50), (3, 5012)])
    def test_the_members_of_a_group(self, n, k):
        page = live(
            f"(int n {n} (>= 0) (<= 3)) (real k 5)"
            "(button b (in-order (foreach i n (jump k (+ (* 10 k) i)))))"
        )
        page.press("b")
        assert page["k"] == k

    def test_the_items_of_a_list_known_only_while_drawing(self):
        page = live(
            "(real a 3) (list[real] xs {a (* 2 a)}) (real k 0)"
            "(button b (in-order (foreach x xs (jump k (+ (* 10 k) x)))))"
        )
        page.press("b")
        assert page["k"] == 36

    @pytest.mark.parametrize(
        ("variable", "shapes"),
        [
            ("(list[circle] xs {a c})", "ac"),
            ("(list[circle] xs (if f {a} {b}))", "b"),
            ("(list[shape] xs const@{a c})", "ac"),
            ("(var xs circle a)", "a"),
            ("(var xs circle|none none)", ""),
        ],
    )
    def test_the_name_of_a_variable(self, variable, shapes):
        assert drawn(f"{variable} (canvas v xs)") == shapes


@rule("canvas-view-box", "writable-targets")
class TestWritesToAttributesThatAreNotFree:
    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="FAULT page-14: a write to the x, y, width or height of a canvas that has none "
        "compiles, and the page refuses the .mtpc as corrupt",
    )
    @pytest.mark.parametrize("attribute", ["x", "y", "width", "height"])
    def test_the_box_of_a_canvas_with_no_box(self, attribute):
        compile_error(f"{SCENE} (canvas v s) (button b1 (jump v.{attribute} 3))")

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="FAULT page-14: a read of the width of a canvas that has none compiles",
    )
    def test_a_read_of_the_box_of_a_canvas_with_no_box(self):
        compile_error(f"{SCENE} (canvas v s) (readout r f'{{v.width}}')")

    @pytest.mark.xfail(
        strict=True,
        raises=pytest.fail.Exception,
        reason="FAULT page-15: a write to a const attribute, to one that the runtime works out, or "
        "to one with no container in the .mtpc compiles",
    )
    @pytest.mark.parametrize(
        ("declared", "writer"),
        [
            ("", "(button t (jump a.name 'x'))"),
            ("", "(text-field t v.name)"),
            ("(real k 0) (play p (jump k 1))", "(button t (jump p.step 1))"),
            ("(real k 0) (play p (jump k 1))", "(toggle t p.playing)"),
            ("(real k 0) (play p (jump k 1) (rest 1))", "(slider t p.rest (from 0) (to 1))"),
            ("(real k 0) (movement m k (to 1) (duration 1))", "(number-field t m.duration)"),
            ("(real k 0) (slider p k (from 0) (to 1))", "(button t (jump p.priority 7))"),
            ("(real k 0) (slider p k (from 0) (to 1))", "(button t (jump p.doc 'x'))"),
        ],
    )
    def test_a_const_attribute(self, declared, writer):
        compile_error(f"{SCENE} (canvas v s) {declared} {writer}")


@rule("readout-signature")
class TestTheFontOfAReadout:
    @pytest.mark.xfail(
        strict=True,
        raises=(AttributeError, ValueError),
        reason="FAULT page-21: the compiler stops with an error of Python when the font "
        "of a readout is a variable that holds a font",
    )
    @pytest.mark.parametrize("value", ["p", "(if f p q)"])
    def test_a_variable_that_holds_a_font(self, value):
        page = live(
            "(bool f true) (font p (family 'x')) (font q (family 'y'))"
            f"(var z font {value}) (readout r 'a' (font z))"
        )
        assert page.text("r") == "a"
