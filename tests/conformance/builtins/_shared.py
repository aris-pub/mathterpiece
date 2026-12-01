"""What the conformance tests of docs/spec/builtins.md share: imports, sources and helpers."""

import math
from fractions import Fraction

import pytest

from ..support import accepted, compile_error, mtpc, obj, same_meaning, value

rule = pytest.mark.rule


def xfail(bead: str, why: str):
    return pytest.mark.xfail(strict=True, reason=f"{bead}: {why}")


# The upper end of the number limit: 10^150 for an int or a ratio, and 1e150 for a real.
INT_LIMIT = 10**150
REAL_LIMIT = 1e150

# A free real with the range 1 to 3, so that a call that reads it is not folded.
K = "(real k 2 (>= 1) (<= 3))"

# A list of known length 3 that is not known in the prove step.
XS = "{k 1 2}"

NEW_LISTS = xfail(
    "mtp-08wd.27", "the compiler has no joined, flattened, slice, has?, index, distinct or repeated"
)

COUNT = xfail("mtp-08wd.27", "count takes no F, and its range is the whole number limit")

NAMES = xfail(
    "mtp-08wd.12",
    "the compiler has sort, reverse, lighten and darken, and no first, places, rgb, tint or shade",
)

PLACES = xfail("mtp-qnfd", "the compiler has no places, and (round X K) rounds to K places")

DEGREES = xfail(
    "mtp-dp9y", "the compiler has no angle type and no unwrap, and asind and the others are reals"
)

ROUNDED = xfail("mtp-ydd4.7.38", "the functions on reals are not correctly rounded")

MIX = xfail("mtp-nk2w", "the compiler rounds the channels of a mixed color halves to even")

MIN_MAX = xfail("mtp-08wd.11", "min and max evaluate to a real, and take no key")

FOLDED_NONE = xfail("mtp-ydd4.7.48", "min and max of no items are rejected when folded")

RANGE = xfail("mtp-z8i1", "range needs a gap or a num")

FMT = xfail(
    "mtp-08wd.19",
    "fmt writes a ratio as a real, and a bool, a complex, a point and a list as Python",
)

STEPS = xfail("mtp-6a4r", "the compiler has no steps")

LERP_COLORS = xfail("mtp-08wd.16", "lerp takes no colors")

POLAR = xfail("mtp-1vyc", "the compiler has to-polar")


def lit(x) -> str:
    """A number as an mtp literal."""
    if isinstance(x, Fraction):
        return f"{x.numerator}/{x.denominator}"
    return repr(x)


def kind(expr: str, decls: str = "") -> str:
    """The type of an expression known when compiling, as type-of names it."""
    return value(f"{decls} (string v (type-of {expr}))", "v")


def checked(src: str) -> bool:
    """The .mtpc holds a check for v, since the prover cannot count its value as meeting its
    conditions."""
    slot = obj(mtpc(src), "v")["value"]
    return "bound" in slot and slot["bound"][0] == "check"


def _past(x, t: str, up: bool):
    if t == "int":
        return x + 1 if up else x - 1
    return math.nextafter(float(x), math.inf if up else -math.inf)


def range_is(decls: str, expr: str, lo, hi, t: str = "real") -> None:
    """The range of expr, after the declarations decls, is from lo to hi.

    lo or hi None stands for the end of the number limit. A condition at an end of the range is
    proved, and a condition just inside it is not."""
    limit = INT_LIMIT if t == "int" else REAL_LIMIT
    low = -limit if lo is None else lo
    high = limit if hi is None else hi

    def src(a, b):
        return f"{decls} ({t}|none v {expr} (>= {lit(a)}) (<= {lit(b)}))"

    assert not checked(src(low, high))
    assert checked(src(_past(low, t, True) if lo is not None else -limit // 10, high))
    assert checked(src(low, _past(high, t, False) if hi is not None else limit // 10))


def has_type(decls: str, expr: str, t: str) -> None:
    accepted(f"{decls} ({t} v {expr})")


def known_length(decls: str, expr: str, n: int, t: str = "real") -> None:
    """expr is a list of the known length n: its item n - 1 is never none, and it has no item n."""
    accepted(f"{decls} ({t} v (. {expr} {n - 1}))")
    compile_error(f"{decls} ({t} v (. {expr} {n}))")


def no_known_length(decls: str, expr: str, t: str = "real") -> None:
    """expr is a list with no known length, so its item 0 may be none."""
    compile_error(f"{decls} ({t} v (. {expr} 0))")


__all__ = [
    "Fraction",
    "math",
    "pytest",
    "accepted",
    "compile_error",
    "mtpc",
    "obj",
    "same_meaning",
    "value",
    "rule",
    "xfail",
    "INT_LIMIT",
    "REAL_LIMIT",
    "K",
    "XS",
    "NEW_LISTS",
    "COUNT",
    "NAMES",
    "PLACES",
    "DEGREES",
    "ROUNDED",
    "MIX",
    "MIN_MAX",
    "FOLDED_NONE",
    "RANGE",
    "FMT",
    "STEPS",
    "LERP_COLORS",
    "POLAR",
    "lit",
    "kind",
    "checked",
    "range_is",
    "has_type",
    "known_length",
    "no_known_length",
]
