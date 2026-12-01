"""Conformance tests of the rule one-on-view (docs/spec/lifecycle.md)."""

from ._shared import GROUPS, MOVE, ONE_ON_VIEW, SCENE, accepted, canvas, compile_error, rule

OTHER = "(move j (to 1) (duration 1))"


@rule("one-on-view")
class TestOneOnView:
    @ONE_ON_VIEW
    def test_two_on_view_listeners_in_one_canvas(self):
        compile_error(canvas(f"(on-view {MOVE}) (on-view {OTHER})"))

    def test_one_on_view_in_each_of_two_canvases(self):
        accepted(f"{SCENE}(canvas v s (on-view {MOVE})) (canvas w s (on-view {OTHER}))")

    @GROUPS
    def test_two_movements_in_one_on_view(self):
        accepted(canvas(f"(on-view (at-once {MOVE} {OTHER}))"))
