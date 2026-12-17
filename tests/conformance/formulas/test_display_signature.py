"""Conformance tests of the rule display-signature (docs/spec/formulas.md)."""

from mathterpiece.errors import CompileError

from ._shared import accepted, mtpc, obj, pytest, rule

FORMULA = "(formula f $'x') "


def refused(src: str) -> CompileError:
    with pytest.raises(CompileError) as e:
        accepted(src)
    return e.value


@rule("display-signature")
class TestDisplaySignature:
    def test_the_kind_is_block_by_default(self):
        assert obj(mtpc(FORMULA + "(display d f)"), "d")["as"] == "block"

    @pytest.mark.parametrize("kind", ["block", "inline"])
    def test_a_kind_written_as_a_literal(self, kind):
        assert obj(mtpc(FORMULA + f"(display d f (kind '{kind}'))"), "d")["as"] == kind

    def test_a_kind_read_from_a_const_variable(self):
        src = "(string k const@'inline') " + FORMULA + "(display d f (kind k))"
        assert obj(mtpc(src), "d")["as"] == "inline"

    def test_a_kind_that_a_control_writes_to_is_an_error(self):
        e = refused(
            "(string k 'block') " + FORMULA + "(display d f (kind k)) (text-field t k)"
        )
        assert "display-signature" in e.rules
        assert "known when compiling" in str(e)

    @pytest.mark.parametrize("kind", ["'foo'", "3", "none", "true"])
    def test_a_kind_that_is_not_block_or_inline_is_an_error(self, kind):
        e = refused(FORMULA + f"(display d f (kind {kind}))")
        assert "display-signature" in e.rules
        assert "'block' or 'inline'" in str(e)

    def test_a_display_with_no_formula_is_an_error(self):
        e = refused(FORMULA + "(display d)")
        assert "display-signature" in e.rules
        assert "formula" in str(e)

    def test_a_display_with_only_a_kind_is_an_error(self):
        e = refused(FORMULA + "(display d (kind 'inline'))")
        assert "display-signature" in e.rules

    def test_a_display_has_no_argument_label(self):
        e = refused(FORMULA + "(display d f (label 'the formula'))")
        assert "display-signature" in e.rules
        assert "no argument 'label'" in str(e)

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.116: the .mtpc holds no formula")
    def test_a_formula_chosen_by_an_if(self):
        src = "(formula g $'y') (bool on true) " + FORMULA + "(display d (if on f g))"
        assert obj(mtpc(src), "d")["formula"] is not None

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.116: the compiler accepts it")
    def test_a_display_with_two_formulas_is_an_error(self):
        refused("(formula g $'y') " + FORMULA + "(display d f g)")
