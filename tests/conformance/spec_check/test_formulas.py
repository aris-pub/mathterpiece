import pytest

from ..live import live
from ..support import compile_error, rejected

rule = pytest.mark.rule


TWO = r"(formula f $'\term{a-0}{x}\term{a-1}{y}'"
NESTED = r"(formula f $'\term{a}{x\term{b}{y}} + \term{c}{z}' (exists-when a on))"


@rule("formula-terms", "body-let-foreach", "terms")
class TestLetAndForeachInAFormula:
    """The items of a let and of a foreach stand in its place in the body of the formula."""

    @pytest.mark.parametrize(
        "item, tex",
        [
            ("(let ((q 3)) (term a-1 f'{q}'))", "3"),
            ("(foreach i 1 (term a-1 f'{i}'))", "0"),
            ("(foreach i 1 (exists-when a-1 false))", None),
            ("(let ((q 3)) (real w q) (term a-1 f'{w}'))", "3.0"),
            ("(defaults (padding 4)) (let ((q 3)) (term a-1 f'{q}'))", "3"),
        ],
    )
    def test_its_items_are_read(self, item, tex):
        page = live(f"{TWO} {item}) (string|none v f.a-1.tex)")
        assert page["v"] == tex

    @pytest.mark.parametrize(
        "item",
        [
            "(foreach i 2 (term a-1 'q'))",
            "(let ((q 3)) (term a-1 f'{q}')) (term a-1 'q')",
            "(term @'a-{1}' 'p') (term a-1 'q')",
        ],
    )
    def test_a_term_has_one_form_in_all_the_copies(self, item):
        compile_error(f"{TWO} {item})")

    def test_an_exists_when_for_each_copy(self):
        src = f"(bool on true) {TWO} (foreach i 2 (exists-when @'a-{{i}}' (if (= i 0) on true))))"
        page = live(f"{src} (string|none v f.a-0.tex) (string|none w f.a-1.tex)")
        page["on"] = False
        assert page.values("v", "w") == [None, "y"]
        compile_error(f"{src} (string v f.a-0.tex)")

    def test_the_terms_of_a_string_that_is_not_a_literal(self):
        page = live(
            r"(string s const@$'\term{a-0}{x}\term{a-1}{y}')"
            "(formula f s (foreach i 2 (term @'a-{i}' f'{i}'))) (string v f.a-1.tex)"
        )
        assert page["v"] == "1"

    def test_a_term_for_each_copy(self):
        page = live(f"{TWO} (foreach i 2 (term @'a-{{i}}' f'{{i}}'))) (string v f.a-1.tex)")
        assert page["v"] == "1"


@rule("formula-terms", "name-characters")
class TestNamesOfTerms:
    @rule("terms")
    @pytest.mark.parametrize("name", ["3", "'a'", "q"])
    def test_a_form_names_a_term_of_the_formula(self, name):
        compile_error(rf"(real q 1) (formula f $'\term{{a}}{{x}}' (term {name} 'y'))")

    @pytest.mark.parametrize("name", ["1a", "a b", "a_", "true"])
    def test_a_text_that_is_no_name(self, name):
        rejected(rf"(formula f $'\term{{{name}}}{{x}}')")

    def test_a_name_with_a_question_mark(self):
        assert live(r"(formula f $'\term{a?}{x}') (string v f.a?.tex)")["v"] == "x"


@rule("term-text")
class TestTexOfATerm:
    @pytest.mark.parametrize(
        "tex, read, value",
        [
            (r"\term{a}{1\term{b}{2\term{c}{x}}}", "f.a.tex", "12q"),
            (r"\term{a}{\{x_1^{\term{c}{2}}\}}", "f.a.tex", r"\{x_1^{q}\}"),
            (r"\term{a}{ x }\term{c}{}", "f.a.tex", " x "),
        ],
    )
    def test_the_marked_text_with_the_terms_in_it(self, tex, read, value):
        page = live(f"(string s 'z') (formula f $'{tex}' (term c s)) (string v {read})")
        page["s"] = "q"
        assert page["v"] == value


@rule("term-exists")
class TestReadsOfATermThatIsGone:
    def test_the_term_and_the_term_that_it_holds(self):
        page = live(
            f"(bool on true) {NESTED} (unit|none a f.a.opacity) (string|none b f.b.tex)"
            "(unit c f.c.opacity) (bool gone (none? f.b))"
        )
        names = ("a", "b", "c", "gone")
        assert page.values(*names) == [1, "y", 1, False]
        page["on"] = False
        assert page.values(*names) == [None, None, 1, True]
        page["on"] = True
        assert page.values(*names) == [1, "y", 1, False]

    def test_a_form_of_a_term_that_may_not_exist(self):
        inner = NESTED[:-1] + " (term b 'q'))"
        assert live(f"(bool on true) {inner} (string|none v f.b.tex)")["v"] == "q"

    def test_the_type_of_a_read_in_the_body_of_the_formula(self):
        body = NESTED[:-1]
        assert live(f"(bool on true) {body} (unit|none w b.opacity)) (unit|none v f.w)")["v"] == 1
        compile_error(f"(bool on true) {body} (unit w b.opacity))")

    def test_the_type_of_an_attribute_of_the_inner_term(self):
        compile_error(f"(bool on true) {NESTED} (unit v f.b.opacity)")

    @pytest.mark.parametrize("name", ["a", "b"])
    def test_the_type_of_its_tex(self, name):
        compile_error(f"(bool on true) {NESTED} (string v f.{name}.tex)")


@rule("formula-defaults")
class TestDefaultsOnThePage:
    def test_a_write_to_one_term_leaves_the_others(self):
        page = live(
            r"(formula f $'\term{a}{x}\term{b}{y}' (defaults (padding 2)))"
            "(button go (jump f.a.padding 5)) (list[real] v {f.a.padding f.b.padding})"
        )
        assert page["v"] == [2, 2]
        page.press("go")
        assert page["v"] == [5, 2]

    def test_like_copies_what_the_form_of_a_term_sets(self):
        page = live(
            r"(formula f $'\term{a}{x}\term{b}{y}' (defaults (padding 2) (rounding 3))"
            " (term a (padding 1)) (term b (like a)))"
            "(list[real] v {f.b.padding f.b.rounding})"
        )
        assert page["v"] == [1, 3]
