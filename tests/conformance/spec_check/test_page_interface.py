"""Rules of docs/spec/page-interface.md, checked from the text of the spec alone."""

import pytest

from ..live import PageError, live
from ..support import compile_error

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

    @pytest.mark.xfail(
        strict=True,
        raises=AssertionError,
        reason="FAULT page-12: the shapes that a let or a foreach in the body of a canvas gives "
        "are left out of the .mtpc, and the canvas draws nothing",
    )
    @pytest.mark.parametrize(
        ("items", "shapes"),
        [
            ("(foreach q {a c} q)", "ac"),
            ("(foreach i 2 g[i])", "ab"),
            ("(let ((q a)) q)", "a"),
            ("a (foreach q {b c} q)", "abc"),
        ],
    )
    def test_a_let_or_a_foreach(self, items, shapes):
        assert drawn(f"(canvas v {items})") == shapes

    @pytest.mark.xfail(
        strict=True,
        raises=PageError,
        reason="FAULT page-13: the page refuses the .mtpc of a canvas that holds the name of a "
        "variable as corrupt",
    )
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
