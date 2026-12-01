"""Conformance tests of the rule view-listener-signatures (docs/spec/lifecycle.md).

An on-live or an on-quiet with no movement is not tested: its signature requires a movement,
while the rule mtpc-listener-entries (docs/spec/compiled-format.md) writes one."""

from ._shared import (
    GROUPS,
    MOVE,
    SHOW_DOC,
    VIEW_LISTENERS,
    VIEW_MOVEMENT,
    accepted,
    appear,
    canvas,
    compile_error,
    pytest,
    rejected,
    rule,
    shown,
    view_listener,
)


@rule("view-listener-signatures")
class TestViewListenerSignatures:
    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_a_view_listener_takes_a_movement(self, kind):
        accepted(canvas(view_listener(kind)))

    @GROUPS
    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_a_view_listener_takes_any_movement(self, kind):
        group = f"(in-order {MOVE} (wait 1) (move j (to 1) (duration 2)))"
        own = f"({kind} {group})"
        accepted(canvas(f"(on-live {MOVE}) {own}" if kind == "on-quiet" else own))

    @VIEW_MOVEMENT
    @pytest.mark.parametrize("kind", ["on-view", "on-ready"])
    def test_an_on_view_and_an_on_ready_need_a_movement(self, kind):
        accepted(canvas(f"({kind} {MOVE})"))
        compile_error(canvas(f"({kind})"))
        compile_error(canvas(f"({kind} (active true))"))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_a_view_listener_takes_no_source(self, kind):
        rejected(canvas(f"({kind} c {MOVE})"))

    @GROUPS
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_take_a_shape_and_a_movement(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))
        accepted(shown(f"({kind} g {appear('a', 'e')})"))

    @SHOW_DOC
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_take_a_doc(self, kind):
        accepted(shown(f"({kind} c {appear('c')} (doc 'Fades c in.'))"))

    @GROUPS
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    @pytest.mark.parametrize("arg", ["(active true)", "(priority 500)", "(<= k 5)", "(as p)"])
    def test_on_show_and_on_hide_take_no_other_argument(self, kind, arg):
        accepted(shown(f"({kind} c {appear('c')})"))
        compile_error(shown(f"({kind} c {appear('c')} {arg})"))

    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_the_source_of_on_show_and_on_hide_is_a_shape(self, kind):
        rejected(shown(f"({kind} k {appear('c')})"))

    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_need_a_movement(self, kind):
        rejected(shown(f"({kind} c)"))
