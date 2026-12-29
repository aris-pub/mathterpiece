"""Conformance tests of the rule term-text (docs/spec/formulas.md)."""

from ._shared import compile_error, mtpc, obj, rule


@rule("term-text")
class TestTermText:
    def test_the_tex_of_a_term(self):
        d = mtpc("(formula f $'\\term{a}{x}' (term a 'y' (fill #'red')))")
        assert obj(d, "f.a")["attrs"]["tex"]["free"] == "y"

    def test_the_tex_of_a_term_may_follow_a_variable(self):
        d = mtpc("(formula f $'\\term{v}{}' (real q 1) (term v f'{(* 2 q):.2f}'))")
        assert "bound" in obj(d, "f.v")["attrs"]["tex"]

    def test_the_tex_of_a_term_is_a_string(self):
        compile_error("(formula f $'\\term{a}{x}' (term a 3))")

    def test_the_tex_of_a_term_after_its_named_arguments(self):
        compile_error("(formula f $'\\term{a}{x}' (term a (fill #'red') 'y'))")

    def test_a_tex_on_a_term_that_holds_terms(self):
        compile_error("(formula f $'\\term{a}{x+\\term{b}{y}}' (term a 'z'))")

    def test_the_tex_of_a_term_with_no_string(self):
        d = mtpc("(formula f $'\\term{a}{x}')")
        assert obj(d, "f.a")["attrs"]["tex"]["const"] == "x"

    def test_the_tex_of_a_term_that_holds_a_term(self):
        d = mtpc("(formula f $'\\term{area}{(\\term{side}{a + b})^2}')")
        assert obj(d, "f.area")["attrs"]["tex"]["const"] == "(a + b)^2"
