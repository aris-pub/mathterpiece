"""Conformance tests of the rule view-listener-signatures (docs/spec/lifecycle.md)."""

from ._shared import (
    MOVE,
    SCENE,
    VIEW_LISTENERS,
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

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_a_view_listener_takes_any_movement(self, kind):
        group = f"(in-order {MOVE} (wait 1) (move j (to 1) (duration 2)))"
        own = f"({kind} {group})"
        accepted(canvas(f"(on-live {MOVE}) {own}" if kind == "on-quiet" else own))

    @pytest.mark.parametrize("kind", ["on-view", "on-ready", "on-live", "on-quiet"])
    def test_each_view_listener_but_on_show_and_on_hide_needs_a_movement(self, kind):
        # An on-quiet is in a view that also holds an on-live (Rule on-quiet-needs-on-live).
        live = f"(on-live {MOVE}) " if kind == "on-quiet" else ""
        accepted(canvas(f"{live}({kind} {MOVE})"))
        compile_error(canvas(f"{live}({kind})"))
        compile_error(canvas(f"{live}({kind} (active true))"))

    @pytest.mark.parametrize("kind", VIEW_LISTENERS)
    def test_a_view_listener_takes_no_source(self, kind):
        rejected(canvas(f"({kind} c {MOVE})"))

    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_take_a_shape_and_a_movement(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))
        accepted(shown(f"({kind} g {appear('a', 'e')})"))

    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_on_show_and_on_hide_take_a_doc(self, kind):
        accepted(shown(f"({kind} c {appear('c')} (doc 'Fades c in.'))"))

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


@rule("view-listener-signatures")
class TestACallOfAFunctionThatEvaluatesToAMovement:
    @pytest.mark.parametrize("kind", ["on-view", "on-ready", "on-live", "on-quiet"])
    def test_a_call(self, kind):
        live = f"(on-live {MOVE}) " if kind == "on-quiet" else ""
        go = "(func[movement] go ((real x)) (move k (to x)))"
        accepted(f"{SCENE}{go} (canvas v s {live}({kind} (go 1)))")
        number = "(func number ((real x)) (+ x 1))"
        compile_error(f"{SCENE}{number} (canvas v s {live}({kind} (number 1)))")
