"""Conformance tests of the rule listeners-in-views (docs/spec/grammar.md)."""

from mathterpiece.errors import CompileError

from ._shared import accepted, compile_error, mtpc, pytest, rule


@rule("listeners-in-views")
class TestListenersInViews:
    def test_a_listener_at_the_top_level_is_an_error(self):
        compile_error(
            "(real k 0) (scene s (circle c (r 1))) (on-click c (move k (to 1) (duration 1)))"
        )

    def test_a_listener_is_heard_in_its_own_view(self):
        d = mtpc(
            "(real k 0) (scene s (circle c (r 1)))"
            " (canvas v s (on-click c (move k (to 1) (duration 1)))) (canvas w s)"
        )
        listener = next(o for o in d["objects"] if o["kind"] == "on-click")
        assert listener["parent"] == d["names"]["v"]

    def test_a_listener_on_its_own_view_leaves_out_its_name(self):
        accepted("(real k 0) (scene s) (canvas v s (on-view (move k (to 1) (duration 1))))")

    @pytest.mark.parametrize(
        "src",
        [
            "(canvas v s (on-view v (move k (to 1) (duration 1))))",
            "(canvas v s (on-ready v (move k (to 1) (duration 1))))",
            "(canvas v s (on-live v (move k (to 1) (duration 1))))",
            "(readout v 'a' (on-quiet v (move k (to 1) (duration 1))))",
        ],
    )
    def test_a_listener_on_its_own_view_written_with_its_name(self, src):
        with pytest.raises(CompileError) as e:
            accepted("(real k 0) (scene s) " + src)
        assert "listeners-in-views" in e.value.rules

    def test_a_listener_has_no_in(self):
        compile_error(
            "(real k 0) (scene s (circle c (r 1)))"
            " (canvas v s (on-click c (move k (to 1) (duration 1)) (in v)))"
        )

    @pytest.mark.parametrize("listener", ["(on-drag c c.pos)", "(on-click c (move none))"])
    @pytest.mark.parametrize(
        "src",
        [
            "(func f ((real x)) x) (real v (f {}))",
            "(real v {})",
            "(real v (+ 1 {}))",
            "(list[real] v {{{}}})",
            "(func f () {})",
            "(real v (let ((x {})) 1))",
            "(string v (type-of {}))",
            "(button b {})",
            "(canvas w s (on-click c (move c.r (to {}))))",
            "(canvas w s (let ((x {})) (on-click c (move none))))",
        ],
    )
    def test_a_listener_outside_the_body_of_a_view_is_an_error(self, src, listener):
        compile_error("(scene s (circle c (r 1))) " + src.format(listener))

    def test_a_listener_in_a_let_or_a_foreach_of_the_body_of_a_view(self):
        accepted(
            "(scene s (circle c (r 1)) (circle d (r 1)))"
            " (canvas v s (let ((i 2)) (on-click c (move c.r (to i)))))"
            " (canvas w s (foreach x {c d} (on-click x (move x.r (to 2)))))"
        )

    @pytest.mark.parametrize(
        "listener",
        [
            "(on-click c (move none))",
            "(on-click (move none))",
            "(on-drag c c.pos)",
            "(on-pointermove (move none))",
            "(on-release c (move none))",
            "(on-dragstart c (move none))",
            "(on-dragend c (move none))",
            "(on-enter c (move none))",
            "(on-leave c (move none))",
            "(on-click f.t (move none))",
            "(on-view (move none))",
            "(on-ready (move none))",
            "(on-show c (at-once (move c.drawn (to 1)) (move c.opacity (to 1))))",
            "(on-hide c (at-once (move c.drawn (to 0)) (move c.opacity (to 0))))",
        ],
    )
    @pytest.mark.parametrize("around", ["{}", "(let ((i 2)) {})", "(foreach i 2 {})"])
    def test_a_readout_holds_no_other_listener_than_on_live_and_on_quiet(self, listener, around):
        before = "(scene s (circle c (r 1))) (formula f $'\\term{t}{x}') "
        compile_error(f"{before}(readout q 'a' {around.format(listener)})")

    @pytest.mark.parametrize("around", ["{}", "(let ((i 2)) {})"])
    def test_a_readout_holds_an_on_live_and_an_on_quiet(self, around):
        listeners = around.format("(on-live (move none)) (on-quiet (move none))")
        accepted(f"(readout q 'a' (on-live (move none)) {listeners})")

    def test_a_parameter_may_have_the_type_of_a_listener(self):
        accepted("(func f ((on-click k)) (type-of k))")

    @pytest.mark.parametrize(
        "listener",
        [
            "(on-view (move none))",
            "(on-ready (move none))",
            "(on-pointermove (move none))",
            "(on-pointermove c (move none))",
            "(on-click c (move none))",
            "(on-click (move none))",
            "(on-click (as p) (move c.x (to p.x)))",
            "(on-click {(move none)}[0])",
            "(on-drag c c.pos)",
            "(on-release c (move none))",
            "(on-dragstart c (move none))",
            "(on-dragend c (move none))",
            "(on-enter c (move none))",
            "(on-leave c (move none))",
            "(on-click g.t (move none))",
            "(on-show c (at-once (move c.drawn (to 1)) (move c.opacity (to 1))))",
        ],
    )
    @pytest.mark.parametrize("around", ["{}", "(let ((i 2)) {})", "(foreach i 2 {})"])
    def test_a_display_holds_no_listener_on_a_shape_or_on_another_formula(self, listener, around):
        before = (
            "(scene s (circle c (r 1))) (formula f $'\\term{t}{x}') (formula g $'\\term{t}{x}') "
        )
        compile_error(f"{before}(display d f {around.format(listener)})")

    @pytest.mark.parametrize("around", ["{}", "(let ((i 2)) {})", "(foreach i 1 {})"])
    def test_a_display_holds_listeners_on_the_terms_of_its_formula(self, around):
        listeners = around.format(
            "(on-click f.t (move none)) (on-enter f.t (move none)) (on-leave f.t (move none))"
            " (on-live (move none)) (on-quiet (move none))"
        )
        accepted(f"(real k 0) (formula f $'\\term{{t}}{{x}}') (display d f {listeners})")

    @pytest.mark.parametrize("listener", ["on-click", "on-enter", "on-leave", "on-drag"])
    @pytest.mark.parametrize("around", ["{}", "(let ((i 2)) {})", "(let ((u f.t)) {})"])
    def test_a_canvas_holds_no_listener_on_a_term(self, listener, around):
        source = "u" if "((u " in around else "f.t"
        listener = f"({listener} {source} (move k (to 1) (duration 0)))"
        compile_error(
            "(real k 0) (scene s (circle c (r 1))) (formula f $'\\term{t}{x}')"
            f" (canvas v s {around.format(listener)})"
        )
