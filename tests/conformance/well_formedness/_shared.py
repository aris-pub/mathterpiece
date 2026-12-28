"""What the conformance tests of docs/spec/well-formedness.md share: imports, sources and
helpers."""

import math
from fractions import Fraction

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from mathterpiece.errors import CompileError

from ..support import accepted, compile_error, examples, moves, mtpc, obj, rejected, value

rule = pytest.mark.rule


INT_LIMIT_END = 10**150


def lit(x) -> str:
    """A number as an mtp literal: an int, a ratio n/d, or a real with a point or an exponent."""
    if isinstance(x, Fraction):
        return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else f"{x.numerator}/1"
    return repr(x)


def probe(t: str, cond: str) -> str:
    """A function whose parameter has the type t with the condition cond, which returns it."""
    return f"(func probe ((({t} {cond}) x)) x) "


def range_is(src: str, lo, hi, t: str = "real") -> None:
    """The range of the expression E of each (probe E) in src is from lo to hi.

    The prover counts an argument as meeting a comparison when its range lies inside it, and an
    argument that it cannot count is a compile error. So the range is lo to hi when the argument
    meets (>= lo) and (<= hi), and meets neither (> lo) nor (< hi)."""
    accepted(probe(t, f"(>= {lit(lo)}) (<= {lit(hi)})") + src)
    compile_error(probe(t, f"(> {lit(lo)})") + src)
    compile_error(probe(t, f"(< {lit(hi)})") + src)


def expr_range_is(decls: str, expr: str, lo, hi, t: str = "real") -> None:
    """The range of expr, after the declarations decls, is from lo to hi."""
    range_is(f"{decls} ({t}|none v (probe {expr}))", lo, hi, t)


def real_var(name: str, lo, hi) -> str:
    return f"(real {name} {lit(lo)} (>= {lit(lo)}) (<= {lit(hi)}))"


def int_var(name: str, lo: int, hi: int) -> str:
    return f"(int {name} {lo} (>= {lo}) (<= {hi}))"


def has_check(src: str, name: str) -> bool:
    slot = obj(mtpc(src), name)["value"]
    return "bound" in slot and slot["bound"][0] == "check"


__all__ = [
    "CompileError",
    "Fraction",
    "math",
    "pytest",
    "assume",
    "example",
    "given",
    "st",
    "accepted",
    "compile_error",
    "examples",
    "moves",
    "mtpc",
    "obj",
    "rejected",
    "value",
    "rule",
    "INT_LIMIT_END",
    "lit",
    "probe",
    "range_is",
    "expr_range_is",
    "real_var",
    "int_var",
    "has_check",
]
