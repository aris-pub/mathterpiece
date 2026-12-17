"""Conformance tests of the rule formula-defaults (docs/spec/formulas.md)."""

from ._shared import compile_error, free, mtpc, pytest, rule, same_meaning

TEX = "$'\\term{a}{x}\\term{b}{y}'"


@rule("formula-defaults")
class TestFormulaDefaults:
    def test_defaults_in_a_formula(self):
        same_meaning(
            f"(formula f {TEX} (defaults (fill #'red')) (term a (fill #'blue')))",
            f"(formula f {TEX} (term a (fill #'blue')) (term b (fill #'red')))",
        )

    def test_a_term_form_that_sets_another_attribute_gets_the_default(self):
        same_meaning(
            f"(formula f {TEX} (defaults (padding 3) (opacity 0.5)) (term a (fill #'blue')))",
            f"(formula f {TEX} (term a (fill #'blue') (padding 3) (opacity 0.5))"
            " (term b (padding 3) (opacity 0.5)))",
        )

    @pytest.mark.parametrize(
        "attr, written",
        [
            ("fill", "#'red'"),
            ("opacity", "0.5"),
            ("background", "#'yellow'"),
            ("outline", "#'blue'"),
            ("outline-width", "2"),
            ("padding", "3"),
            ("rounding", "4"),
        ],
    )
    def test_each_attribute_of_a_term(self, attr, written):
        same_meaning(
            f"(formula f {TEX} (defaults ({attr} {written})))",
            f"(formula f {TEX} (term a ({attr} {written})) (term b ({attr} {written})))",
        )

    @pytest.mark.parametrize(
        "src",
        [
            f"(formula f (defaults (padding 3)) {TEX} (term a (fill #'red')))",
            f"(formula f {TEX} (term a (fill #'red')) (defaults (padding 3)))",
            f"(formula f {TEX} (real k 1) (defaults (padding 3)))",
        ],
    )
    def test_the_defaults_come_after_the_string_and_before_the_body(self, src):
        compile_error(src)

    @pytest.mark.parametrize("arg", ["(padding -3)", "(r 3)"])
    def test_a_default_outside_the_signature_of_a_term(self, arg):
        compile_error(f"(formula f {TEX} (defaults {arg}))")

    def test_the_example_of_the_rule(self):
        d = mtpc(f"(formula f {TEX} (defaults (padding 3)) (term a (padding 1)))")
        assert free(d, "f.a", "padding") == 1
        assert free(d, "f.b", "padding") == 3

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.117: the compiler accepts it")
    def test_defaults_with_no_items(self):
        compile_error(f"(formula f {TEX} (defaults))")
