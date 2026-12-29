"""Conformance tests of the rule named-arguments-first (docs/spec/grammar.md)."""

from ._shared import accepted, compile_error, mtpc, pytest, rule

LIVE = "(on-live (move k (to 1) (duration 0)))"


@rule("named-arguments-first")
class TestOptionalArgumentsFirst:
    def test_in_any_order_before_the_body(self):
        assert mtpc("(scene s (circle c (r 1) (fill #'red')))") == mtpc(
            "(scene s (circle c (fill #'red') (r 1)))"
        )

    def test_an_optional_argument_after_the_body_is_an_error(self):
        compile_error("(scene s (circle c (r 1)) (background #'white'))")

    def test_like_comes_first(self):
        compile_error("(scene s (circle a (r 1)) (circle b (fill #'red') (like a)))")
        accepted("(scene s (circle a (r 1)) (circle b (like a) (fill #'red')))")

    def test_the_defaults_of_a_formula(self):
        compile_error("(formula f $'\\term{a}{x}' (term a (fill #'red')) (defaults (padding 3)))")

    def test_the_font_of_a_readout(self):
        compile_error(f"(real k 0) (font f (size 12)) (readout r 'x' {LIVE} (font f))")

    def test_the_kind_of_a_display(self):
        compile_error(f"(real k 0) (formula f $'x') (display d f {LIVE} (kind 'block'))")

    def test_the_font_of_a_readout_before_its_listeners(self):
        accepted(f"(real k 0) (font f (size 12)) (readout r 'x' (font f) {LIVE})")

    def test_the_kind_of_a_display_before_its_listeners(self):
        accepted(f"(real k 0) (formula f $'x') (display d f (kind 'block') {LIVE})")

    @pytest.mark.parametrize(
        "src",
        [
            "(real k 0) (button b (label 'a') (jump k 1))",
            "(real k 0) (play p (label 'a') (move k (to 1)))",
            "(real k 0) (slider s (from 0) (to 1) k)",
            "(scene s (text t (x 1) 'a'))",
            "(formula f $'x') (display d (kind 'block') f)",
            "(font f (size 12)) (readout r (font f) 'a')",
        ],
    )
    def test_a_positional_argument_after_a_named_one_is_an_error(self, src):
        compile_error(src)
