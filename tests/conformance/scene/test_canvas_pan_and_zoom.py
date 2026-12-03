"""Conformance tests of the rule canvas-pan-and-zoom (docs/spec/page-interface.md)."""

from ._shared import accepted, compile_error, mtpc, pytest, rule


def canvas(d: dict) -> dict:
    return next(o for o in d["objects"] if o.get("kind") == "canvas")["attrs"]


@rule("canvas-pan-and-zoom")
class TestCanvasPanAndZoom:
    def test_pan_and_zoom_up_to_10_times(self):
        attrs = canvas(mtpc("(scene s) (canvas v (pan true) (zoom 1 10) s)"))
        assert attrs["pan"]["free"] is True
        assert (attrs["zoom-min"]["free"], attrs["zoom-max"]["free"]) == (1, 10)

    def test_with_neither_a_canvas_does_neither(self):
        attrs = canvas(mtpc("(scene s) (canvas v s)"))
        assert attrs["pan"]["free"] is False
        assert (attrs["zoom-min"]["free"], attrs["zoom-max"]["free"]) == (1, 1)

    @pytest.mark.parametrize("zoom", ["(zoom 0 2)", "(zoom -1 2)", "(zoom 3 2)", "(zoom true)"])
    def test_lo_above_0_and_hi_at_least_lo(self, zoom):
        compile_error(f"(scene s) (canvas v {zoom} s)")

    def test_lo_and_hi_are_known_when_compiling(self):
        source = "(real lo {0}) (real hi (* 2 lo)) (scene s) (canvas v (zoom lo hi) s)"
        accepted(source.format("const@1"))
        compile_error(source.format("1"))
