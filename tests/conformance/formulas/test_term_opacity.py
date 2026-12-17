"""Conformance tests of the rule term-opacity (docs/spec/formulas.md)."""

from ._shared import accepted, compile_error, free, mtpc, rule


@rule("term-opacity")
class TestTermOpacity:
    def test_the_opacity_of_a_term(self):
        d = mtpc("(formula f $'\\term{v}{x}' (term v (opacity 0.5)))")
        assert free(d, "f.v", "opacity") == 0.5

    def test_a_writer_writes_to_the_opacity_of_a_term(self):
        accepted(
            "(formula f $'\\term{v}{x}')"
            " (button b (move f.v.opacity (to 0.3) (duration 0.2)))"
        )

    def test_an_opacity_above_1(self):
        compile_error("(formula f $'\\term{v}{x}' (term v (opacity 2)))")
