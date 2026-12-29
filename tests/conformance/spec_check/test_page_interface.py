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

    @pytest.mark.parametrize(
        "item", ["(foreach i 2 i)", "(let ((q 2)) q)", "(foreach q {a} (foreach i 2 'x'))"]
    )
    def test_a_let_or_a_foreach_that_holds_no_shape(self, item):
        compile_error(f"{SCENE} (canvas v s {item})")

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

    @pytest.mark.parametrize("kind", ["on-ready", "on-live", "on-click s[i]"])
    def test_the_entry_of_a_listener_has_an_exists(self, kind):
        doc = raw_mtpc(
            "(int n 1 (>= 0) (<= 2)) (int k 0) (scene s (circle a) (circle b))"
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
    @pytest.mark.parametrize("attribute", ["x", "y", "width", "height"])
    def test_the_box_of_a_canvas_with_no_box(self, attribute):
        compile_error(f"{SCENE} (canvas v s) (button b1 (jump v.{attribute} 3))")

    def test_the_box_of_a_canvas_with_a_box(self):
        page = live(
            f"{SCENE} (canvas v (x 0) (y 0) (width 1) (height 2) s) (button t (jump v.x 3))"
        )
        page.press("t")
        assert page["v.x"] == 3

    def test_a_let_around_a_movement_hides_no_const_attribute(self):
        compile_error("(scene s (circle c (r const@1))) (button t (let ((q c)) (jump q.r 2)))")

    def test_a_read_of_the_box_of_a_canvas_with_no_box(self):
        compile_error(f"{SCENE} (canvas v s) (readout r f'{{v.width}}')")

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
            ("(real k 0) (play p (jump k 1))", "(toggle t p.buttons)"),
            ("(formula p $'x') (display q p)", "(button t (jump q.kind 'inline'))"),
            ("(string p 'abc')", "(button t (jump p.length 2))"),
            ("(list[int] p {1 2})", "(number-field t p.length)"),
            ("(func p ((real x)) x)", "(button t (jump p.name 'x'))"),
            ("(formula p $'\\term{q}{x}')", "(button t (jump p.q.name 'x'))"),
            ("(record p (real u 1))", "(text-field t p.name)"),
            ("", "(button t (let ((q a)) (jump q.name 'x')))"),
            ("(animation p ((circle who)) (jump who.name 'x'))", "(button t (p a))"),
            ("", "(foreach i 2 (button @'t-{i}' (jump g[i].name 'x')))"),
        ],
    )
    def test_a_const_attribute(self, declared, writer):
        compile_error(f"{SCENE} (canvas v s) {declared} {writer}")


@rule("readout-signature")
class TestTheFontOfAReadout:
    @pytest.mark.parametrize(
        "value, form", [("p", "free"), ("(if f p q)", "bound"), ("(font_ (size 12))", "free")]
    )
    def test_a_variable_that_holds_a_font(self, value, form):
        src = (
            "(bool f true) (font p (size 12)) (font q (size 20))"
            f"(var z font {value}) (readout r 'a' (font z)) (real|none size z.size)"
        )
        page = live(src)
        assert (page.text("r"), page["size"]) == ("a", 12)
        assert [set(o["value"]) for o in raw_mtpc(src)["objects"] if o["name"] == "z"] == [
            {"type", form}
        ]

    def test_a_write_to_such_a_variable(self):
        page = live(
            "(font p (size 12)) (font q (size 20)) (var z font p) (real|none size z.size)"
            "(scene s (text t 'a' (face z))) (canvas v s) (button b (jump z q))"
        )
        page.press("b")
        assert page["size"] == 20


@rule("variables", "mtpc-values", "mtpc-containers")
class TestAVariableThatHoldsAMovement:
    @pytest.mark.parametrize(
        ("declared", "effect", "k"),
        [
            ("(var v movement m)", "v", 5),
            ("(var v movement (if f m n))", "v", 7),
            ("(var v movement (if f m n))", "(in-order (jump f true) v)", 5),
            ("(var v movement m)", "(in-order (jump v n) v)", 7),
            ("(var v movement (move k (to 9) (duration 1)))", "v", 9),
            ("(var v movement (in-order (jump k 3) (jump k (* 2 k))))", "v", 6),
            ("(list[movement] v {m n})", "v[1]", 7),
            ("(var v movement|none none)", "(in-order (jump v m) (or? v n))", 5),
        ],
    )
    def test_the_movement_is_executed(self, declared, effect, k):
        page = live(
            "(real k 0) (bool f false) (movement m k (to 5) (duration 1))"
            f"(movement n k (to 7) (duration 1)) {declared} (button b {effect})"
        )
        page.press("b")
        page.wait(1.5)
        assert page["k"] == k

    def test_its_duration(self):
        src = "(movement m none (duration 2)) (var v movement m) (real|none d v.duration)"
        assert live(src)["d"] == 2
