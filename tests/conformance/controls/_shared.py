"""What the conformance tests of docs/spec/controls.md share: imports and helpers."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ..support import accepted, compile_error, format_errors, free, moves, mtpc, obj, raw_mtpc

rule = pytest.mark.rule


def control(src: str, name: str = "f") -> dict:
    """The control of a source in its .mtpc, which must match the schema."""
    assert format_errors(raw_mtpc(src)) == []
    return obj(mtpc(src), name)


def broken_rule(src: str, label: str) -> None:
    """The prove step rejects the source, with the label of a rule that the source breaks."""
    with pytest.raises(CompileError) as e:
        prove_forms(parse(src))
    assert label in e.value.rules


def given(attribute: dict):
    """The value of a free attribute."""
    return attribute["free"]


def refused(src: str, label: str) -> None:
    """The steps up to the prove step reject the source, with an error that cites the rule with
    this label."""
    forms = parse(src)
    with pytest.raises(CompileError) as e:
        prove_forms(forms, None)
    assert label in e.value.rules


__all__ = [
    "accepted",
    "broken_rule",
    "compile_error",
    "control",
    "free",
    "given",
    "moves",
    "mtpc",
    "obj",
    "pytest",
    "refused",
    "rule",
]
