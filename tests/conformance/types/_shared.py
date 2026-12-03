"""What the conformance tests of docs/spec/types.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, same_meaning

rule = pytest.mark.rule


FACTORIAL = "((int n)) (if (= n 0) 1 (* n (f (- n 1)))))"

__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "same_meaning",
    "rule",
    "FACTORIAL",
]
