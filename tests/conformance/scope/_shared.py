"""What the conformance tests of docs/spec/scope.md share: imports, sources and helpers."""

import pytest

from mathterpiece.errors import CompileError

from ..support import accepted, compile_error, free, in_folder, mtpc, obj, value

rule = pytest.mark.rule


DRAG = "(real a 1 (>= 0) (<= 4)) (scene s (circle p (pos [a 0]) (r 0.2))) "

DOT = "(scene s (dot d))"

__all__ = [
    "pytest",
    "CompileError",
    "accepted",
    "compile_error",
    "free",
    "in_folder",
    "mtpc",
    "obj",
    "value",
    "rule",
    "DRAG",
    "DOT",
]
