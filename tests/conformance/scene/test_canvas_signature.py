"""Conformance tests of the rule canvas-signature (docs/spec/page-interface.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ._shared import accepted, compile_error, mtpc, pytest, rule

SCENE = "(scene s (circle c)) "


def canvas(d: dict) -> dict:
    return next(o for o in d["objects"] if o.get("kind") == "canvas")


def refused(src: str) -> CompileError:
    with pytest.raises(CompileError) as e:
        prove_forms(parse(src))
    return e.value


@rule("canvas-signature")
class TestCanvasSignature:
    def test_every_named_argument(self):
        accepted(
            SCENE + "(canvas v (x -3) (y -2) (width 6) (height 4) (shift-x 1) (shift-y 2)"
            " (rotate 30) (scale-x 2) (scale-y -1) (pan true) (zoom 1 10) (doc 'the figure') s)"
        )

    def test_shift_sets_shift_x_and_shift_y(self):
        accepted(SCENE + "(canvas v (shift [1 2]) s)")

    def test_a_canvas_with_no_items(self):
        assert canvas(mtpc(SCENE + "(canvas v)"))["shows"] == []

    def test_the_items_and_the_listeners(self):
        accepted(
            "(bool show true) " + SCENE + "(canvas v s (when show c) (on-click c (move c.r (to 2)))"
            " (on-view (move c.r (to 3))))"
        )

    @pytest.mark.parametrize(
        "arg", ["(pan 3)", "(shift-x 'a')", "(rotate true)", "(scale-y 'b')", "(x none)"]
    )
    def test_a_named_argument_of_the_wrong_type_is_an_error(self, arg):
        if arg == "(x none)":
            arg = "(x none) (y 0) (width 1) (height 1)"
        compile_error(SCENE + f"(canvas v {arg} s)")

    def test_a_canvas_has_no_argument_label(self):
        e = refused(SCENE + "(canvas v s (label 'the figure'))")
        assert "canvas-signature" in e.rules
        assert "no argument 'label'" in str(e)

    def test_a_canvas_has_no_argument_bogus(self):
        e = refused(SCENE + "(canvas v s (bogus 1))")
        assert "no argument 'bogus'" in str(e)

    def test_a_function_named_label_may_be_called_in_the_body(self):
        accepted(SCENE + "(func label ((bool b)) (if b c none)) (canvas v (label true))")

    @pytest.mark.parametrize("arg", ["(toggle-duration 0.4)", "(toggle-ease cubic-in-out)"])
    def test_a_canvas_has_no_toggle_duration_or_toggle_ease(self, arg):
        # The author, 2026-12-04: a shape is shown or hidden at once, unless it has an on-show or
        # an on-hide.
        e = refused(SCENE + f"(canvas v {arg} s)")
        assert "canvas-signature" in e.rules
        assert f"no argument {arg[1:].split()[0]!r}" in str(e)

    def test_the_mtpc_of_a_canvas_has_no_transition(self):
        assert "transition" not in canvas(mtpc(SCENE + "(canvas v s)"))
