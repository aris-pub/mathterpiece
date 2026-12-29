"""Conformance tests of the rule formula-latex (docs/spec/formulas.md)."""

import json

from mathterpiece.middle.latex import latex_problem

from ..support import ROOT
from ._shared import accepted, compile_error, pytest, rule

# What MathJax 3.2.2 says of 3,000 strings, by scripts/latex_verdicts.cjs.
VERDICTS = json.loads((ROOT / "tests/shared/latex.json").read_text(encoding="utf-8"))


@rule("formula-latex")
class TestFormulaLatex:
    def test_the_strings_that_can_be_typeset_are_those_of_mathjax(self):
        differ = [tex for tex, good in VERDICTS if (latex_problem(tex) is None) != good]
        assert differ == []

    @pytest.mark.parametrize(
        "tex",
        [
            r"\frac{\term{a}{x}}{\sqrt[3]{y}} + \cancel{z}",
            r"\begin{aligned} x &= 1 \\ y &= 2 \end{aligned}",
            r"\newcommand{\half}[1]{\tfrac{1}{2}#1} \half{x}",
            r"\braket{a | b} \coloneqq \boldsymbol{v} \textcolor{red}{x}",
            r"\sum\limits_{k=0}^n k\text{ for $n$ at least }1",
            "",
        ],
    )
    def test_latex_with_the_commands_of_the_rule(self, tex):
        accepted(f"(formula f $'{tex}')")

    @pytest.mark.parametrize(
        "tex",
        [
            r"\frac{x",
            r"\nosuchcommand x",
            r"\left( x",
            r"\begin{matrix} x \end{array}",
            "x^2^3",
            "x & y",
            r"\term{a}{\sqrt}",
        ],
    )
    def test_latex_that_cannot_be_typeset(self, tex):
        compile_error(f"(formula f $'{tex}')")

    def test_the_tex_of_a_term(self):
        src = r"(formula f $'x + \term{a}{y}' (term a TEX))"
        accepted(src.replace("TEX", r"$'\sqrt{z}'"))
        compile_error(src.replace("TEX", r"$'\sqrt{z'"))
        compile_error("(string s const@'x^') " + src.replace("TEX", "s"))
        accepted("(string s 'x^') " + src.replace("TEX", "s"))
