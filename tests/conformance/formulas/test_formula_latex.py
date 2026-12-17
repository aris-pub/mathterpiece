"""Conformance tests of the rule formula-latex (docs/spec/formulas.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("formula-latex")
class TestFormulaLatex:
    def test_latex_with_the_commands_of_the_rule(self):
        accepted("(formula f $'\\frac{\\term{a}{x}}{\\sqrt{y}} + \\cancel{z}')")

    @pytest.mark.xfail(strict=True, reason="the compiler does not check LaTeX yet (mtp-ydd4.7.114)")
    def test_latex_that_cannot_be_typeset(self):
        compile_error("(formula f $'\\frac{x')")
