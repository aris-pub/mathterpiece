"""What the conformance tests of docs/spec/binding-time.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, free, is_bound, mtpc, obj, same_meaning, value

rule = pytest.mark.rule


SLIDER = "(slider sz size (from 0) (to 2))"

__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "free",
    "is_bound",
    "mtpc",
    "obj",
    "same_meaning",
    "value",
    "rule",
    "SLIDER",
]
