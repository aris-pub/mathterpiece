"""Conformance tests of the rules canvas-view-box, canvas-fit and canvas-frame
(docs/spec/page-interface.md): what the compiler accepts and writes for the box and the frame of a
canvas. What a copy of a canvas draws is a matter of the runtime."""

import pytest

from ..support import accepted, compile_error, mtpc

rule = pytest.mark.rule

SCENE = "(scene s (circle c (r 1))) "
BOX = {"x": "(x -3)", "y": "(y -2)", "width": "(width 6)", "height": "(height 4)"}


def canvas(src: str) -> dict:
    return next(o for o in mtpc(SCENE + src)["objects"] if o["kind"] == "canvas")


@rule("canvas-view-box")
class TestCanvasViewBox:
    def test_all_four(self):
        o = canvas(f"(canvas v {' '.join(BOX.values())} s)")
        assert not o.get("fit")
        assert [o["attrs"][a]["free"] for a in BOX] == [-3, -2, 6, 4]

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.119: the compiler accepts part of a box")
    @pytest.mark.parametrize(
        "given", [["x"], ["width"], ["x", "width"], ["x", "y", "width"], ["y", "width", "height"]]
    )
    def test_one_two_or_three_of_them(self, given):
        compile_error(SCENE + f"(canvas v {' '.join(BOX[a] for a in given)} s)")


@rule("canvas-fit")
class TestCanvasFit:
    def test_a_canvas_with_none_of_the_four_fits_its_shapes(self):
        o = canvas("(canvas v s)")
        assert o["fit"] is True and not set(BOX) & set(o["attrs"])


@rule("canvas-frame")
class TestCanvasFrame:
    def test_shift_sets_shift_x_and_shift_y(self):
        with_shift = canvas("(canvas v (shift [1 2]) s)")
        assert with_shift == canvas("(canvas v (shift-x 1) (shift-y 2) s)")

    @pytest.mark.parametrize("other", ["(shift-x 2)", "(shift-y 2)"])
    def test_shift_with_shift_x_or_shift_y(self, other):
        compile_error(SCENE + f"(canvas v (shift [1 2]) {other} s)")

    @pytest.mark.parametrize("box", ["", " ".join(BOX.values())])
    def test_a_frame_with_a_box_and_with_none(self, box):
        accepted(SCENE + f"(canvas v {box} (rotate 90) (scale-x 2) (scale-y -1) s)")
