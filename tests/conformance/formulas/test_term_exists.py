"""Conformance tests of the rule term-exists (docs/spec/formulas.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("term-exists")
class TestTermExists:
    def test_an_exists_when_of_a_term(self):
        accepted("(formula f $'\\term{a}{x}' (bool show true) (exists-when a show))")

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.115: the type of the read has no none")
    def test_a_read_of_a_term_that_may_not_exist_may_be_none(self):
        compile_error(
            "(formula f $'\\term{a}{x}' (bool show true) (exists-when a show)) (real o f.a.opacity)"
        )
