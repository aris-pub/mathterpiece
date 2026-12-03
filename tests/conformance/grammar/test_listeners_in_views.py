"""Conformance tests of the rule listeners-in-views (docs/spec/grammar.md)."""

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
        assert listener["in"] == [d["names"]["v"]]

    def test_a_listener_on_its_own_view_leaves_out_its_name(self):
        accepted("(real k 0) (scene s) (canvas v s (on-view (move k (to 1) (duration 1))))")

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
            "(scene s (circle c (r 1)))"
            " (canvas v s (let ((i 2)) (on-click c (move c.r (to i)))))"
            " (canvas w s (foreach i 2 (on-click c (move c.r (to i)))))"
        )

    def test_a_parameter_may_have_the_type_of_a_listener(self):
        accepted("(func f ((on-click k)) (type-of k))")
