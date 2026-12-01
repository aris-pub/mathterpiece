"""What the conformance tests of docs/spec/well-formedness.md share: imports, sources and
helpers."""

import math
from fractions import Fraction

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from ..support import accepted, compile_error, examples, mtpc, obj, rejected, value

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


OWN_ATTRIBUTES = xfail("mtp-1xob", "a shape may not read its own attributes in its own form")

AS_NAME = xfail("mtp-t8in", "a motif has no (as N)")

MEMBER_THROUGH_GROUP = xfail("mtp-gvrf.6", "a member may not read another member through g")

MEMBERS_LENGTH = xfail("mtp-08wd.34", "a shape in a group may not read g.members.length")

COLLECTION_DEFAULTS = xfail("mtp-08wd.32", "the defaults of a group may read the group")

LIST_ITEM_WRITE = xfail(
    "mtp-ydd4.7.85", "writing an item of a list is 'position 0 is out of range'"
)

GUARD_LIMIT = xfail("mtp-ydd4.7.44", "a guard whose limit reads the target through a bound name")

GUARD_ORDER = xfail("mtp-08wd.29", "a guard may have the limit first")

INT_LIMIT = xfail("mtp-ydd4.7.79", "the range of an int ends at 1e150, just below 10^150")

NARROWING = xfail("mtp-ydd4.7.55", "the prover does not narrow a range in a branch of an if")

KEY_AND_CHOICE = xfail("mtp-08wd.11", "there is no choice, and min and max take no key")

CHOICES = xfail("mtp-ydd4.7.42", "the choices are checked only for a value known when compiling")

LENGTH_ARGUMENT = xfail("mtp-08wd.31", "an argument whose length condition is not proved")

LIST_ITEM_CONDITION = xfail("mtp-08wd.30", "an item of a list whose condition is not proved")

ITEM_BY_INDEX = xfail("mtp-08wd.33", "an item of a list literal has the range of that item alone")

CONTROLS = xfail("mtp-9e62", "a slider is written (slider N TARGET (from LO) (to HI))")

GROUP_EFFECT = xfail("mtp-cg47", "an on-show and an on-hide take no at-once")

POINTER_AS = xfail(
    "mtp-ydd4.7.100", "no listener takes (as N), and an on-drag reads the name pointer"
)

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
    "mtpc",
    "obj",
    "rejected",
    "value",
    "rule",
    "xfail",
    "OWN_ATTRIBUTES",
    "AS_NAME",
    "MEMBER_THROUGH_GROUP",
    "MEMBERS_LENGTH",
    "COLLECTION_DEFAULTS",
    "LIST_ITEM_WRITE",
    "GUARD_LIMIT",
    "GUARD_ORDER",
    "INT_LIMIT",
    "NARROWING",
    "KEY_AND_CHOICE",
    "CHOICES",
    "LENGTH_ARGUMENT",
    "LIST_ITEM_CONDITION",
    "ITEM_BY_INDEX",
    "CONTROLS",
    "GROUP_EFFECT",
    "POINTER_AS",
    "INT_LIMIT_END",
    "lit",
    "probe",
    "range_is",
    "expr_range_is",
    "real_var",
    "int_var",
    "has_check",
]
