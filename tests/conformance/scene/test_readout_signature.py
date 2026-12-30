"""Conformance tests of the rule readout-signature (docs/spec/page-interface.md)."""

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ..live import live
from ._shared import accepted, compile_error, mtpc, obj, pytest, rule


def refused(src: str) -> CompileError:
    with pytest.raises(CompileError) as e:
        prove_forms(parse(src))
    return e.value


@rule("readout-signature")
class TestReadoutSignature:
    def test_every_argument(self):
        accepted(
            "(font big (size 30)) (real x 1)"
            " (readout r f'x = {x}' (font big) (doc 'the value of x')"
            " (on-live (move x (to 2))) (on-quiet (move x (to 1))))"
        )

    def test_the_font_is_none_by_default(self):
        assert obj(mtpc("(readout r 'hi')"), "r")["attrs"]["font"]["free"] is None

    def test_the_value_is_a_string(self):
        compile_error("(readout r 3)")

    def test_a_readout_takes_its_value(self):
        e = refused("(readout r)")
        assert "readout-signature" in e.rules

    def test_a_readout_has_no_argument_label(self):
        e = refused("(readout r 'hi' (label 'the value'))")
        assert "readout-signature" in e.rules
        assert "no argument 'label'" in str(e)

    def test_the_value_may_be_a_let(self):
        # The let of the value is an expression, and a let after it holds listeners.
        page = live(
            "(int k 1) (button b (jump k 7))"
            " (readout r (let ((a (* 2 k))) f'a is {a}') (let ((n 5)) (on-live (jump k n))))"
        )
        assert page.text("r") == "a is 2"
        page.press("b")
        assert page.text("r") == "a is 14"
