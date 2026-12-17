"""Conformance tests of the rule formula-terms (docs/spec/formulas.md)."""

from hypothesis import given
from hypothesis import strategies as st

from ..support import examples
from ._shared import accepted, compile_error, mtpc, obj, pytest, rule

NAMES = st.lists(st.sampled_from(["a", "b", "top", "all", "x1", "gap"]), min_size=1, unique=True)


def terms(src: str, formula: str = "f") -> list[str]:
    """The names of the terms of a formula, in the order of its .mtpc."""
    d = mtpc(src)
    return [d["objects"][i]["term"] for i in obj(d, formula)["members"]]


@rule("formula-terms")
class TestFormulaTerms:
    def test_the_string_declares_its_terms(self):
        accepted("(formula f $'\\term{a}{x}' (defaults (padding 3)) (term a (fill #'red')))")

    @examples(20)
    @given(NAMES, st.booleans())
    def test_a_term_for_each_name_that_the_string_marks(self, names, nested):
        if nested:
            tex = "".join(f"\\term{{{n}}}{{x+" for n in names) + "y" + "}" * len(names)
        else:
            tex = "+".join(f"\\term{{{n}}}{{{n}}}" for n in names)
        assert sorted(terms(f"(formula f $'{tex}')")) == sorted(names)

    def test_terms_nest(self):
        src = "(formula f $'\\term{all}{\\frac{\\term{top}{a}}{b}}' (term top (fill #'red')))"
        assert sorted(terms(src)) == ["all", "top"]

    @pytest.mark.parametrize(
        "tex",
        [
            "\\term{a}{x}+\\term{a}{y}",
            "\\term{a}{\\term{a}{y}}",
            "\\term{a}{\\term{b}{\\term{a}{y}}}",
        ],
    )
    def test_a_name_marked_twice(self, tex):
        compile_error(f"(formula f $'{tex}')")

    def test_a_term_that_the_string_does_not_mark_is_an_error(self):
        compile_error("(formula f $'\\term{a}{x}' (term b (fill #'red')))")

    def test_a_term_before_the_string_is_an_error(self):
        compile_error("(formula f (term a (fill #'red')) $'\\term{a}{x}')")

    def test_a_variable_before_the_string_is_an_error(self):
        compile_error("(formula f (real k 1) $'x')")

    @pytest.mark.parametrize(
        "src",
        [
            "(let ((t $'\\term{a}{x}')) (formula f t (term a (fill #'red'))))",
            "(string t const@$'\\term{a}{x}') (formula f t (term a (fill #'red')))",
            "(formula f (concat $'\\term{a}{x}' 'y') (term a (fill #'red')))",
            "(int n const@2) (formula f f'x^{n}')",
        ],
    )
    def test_a_string_known_when_compiling(self, src):
        accepted(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(string t $'\\term{a}{x}') (formula f t)",
            "(int n 2) (formula f f'x^{n}')",
            "(formula f 3)",
        ],
    )
    def test_a_string_not_known_when_compiling_or_not_a_string(self, src):
        compile_error(src)

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.117: the .mtpc holds no such term")
    def test_a_string_read_from_a_const_variable_marks_its_terms(self):
        assert terms("(string t const@$'\\term{a}{x}') (formula f t)") == ["a"]
