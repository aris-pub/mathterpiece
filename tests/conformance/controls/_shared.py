"""What the conformance tests of docs/spec/controls.md share: imports and helpers."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ..support import accepted, compile_error, free, mtpc

rule = pytest.mark.rule


def refused(src: str, label: str) -> None:
    """The steps up to the prove step reject the source, with an error that cites the rule with
    this label."""
    forms = parse(src)
    with pytest.raises(CompileError) as e:
        prove_forms(forms, None)
    assert label in e.value.rules


__all__ = ["pytest", "accepted", "compile_error", "free", "mtpc", "refused", "rule"]
