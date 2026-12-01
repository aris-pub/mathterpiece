"""What the conformance tests of docs/spec/formulas.md share: imports, sources and helpers."""

import pytest

from ..support import accepted, compile_error, free, mtpc, obj, same_meaning

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


KNOWN_STRING = xfail("mtp-33l1", "a formula's string must be a literal")

TERM_STRING = xfail("mtp-ydd4.7.105", "the string of a term is accepted after its named arguments")

__all__ = [
    "pytest",
    "accepted",
    "compile_error",
    "free",
    "mtpc",
    "obj",
    "same_meaning",
    "rule",
    "xfail",
    "KNOWN_STRING",
    "TERM_STRING",
]
