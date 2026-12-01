"""Conformance tests of the rule on-quiet-needs-on-live (docs/spec/lifecycle.md)."""

from ._shared import MOVE, SCENE, accepted, canvas, compile_error, rule

BACK = "(move k (to 0) (duration 1))"


@rule("on-quiet-needs-on-live")
class TestOnQuietNeedsOnLive:
    def test_an_on_quiet_in_a_canvas_with_an_on_live(self):
        accepted(canvas(f"(on-live {MOVE}) (on-quiet {BACK})"))
        accepted(canvas(f"(on-quiet {BACK}) (on-live {MOVE})"))

    def test_an_on_quiet_in_a_canvas_with_no_on_live(self):
        compile_error(canvas(f"(on-quiet {BACK})"))

    def test_an_on_live_in_another_view(self):
        compile_error(f"{SCENE}(canvas v s (on-live {MOVE})) (canvas w s (on-quiet {BACK}))")

    def test_an_on_quiet_in_a_display_and_in_a_readout(self):
        accepted(f"{SCENE}(display disp f (on-live {MOVE}) (on-quiet {BACK}))")
        accepted(f"{SCENE}(readout r 'x' (on-live {MOVE}) (on-quiet {BACK}))")
        compile_error(f"{SCENE}(display disp f (on-quiet {BACK}))")
        compile_error(f"{SCENE}(readout r 'x' (on-quiet {BACK}))")
