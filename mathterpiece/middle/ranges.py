"""The ranges of the prove step (Rule ranges and Rule range-rules, docs/spec/well-formedness.md).

A range is a closed interval (lo, hi) whose ends are ints, ratios or binary64 numbers. Each end is
worked out with the functions of evaluation (numbers.py) at the ends of the ranges of the
arguments, and clamped to the number limit."""

from __future__ import annotations

import math
from fractions import Fraction

from mathterpiece.middle import numbers as num

Range = tuple  # (lo, hi)


def whole(k: int) -> Range:
    """The whole number limit, for a result of kind k (0 int, 1 ratio, 2 real)."""
    if k >= 2:
        return (-num.REAL_LIMIT, num.REAL_LIMIT)
    return (-num.LIMIT, num.LIMIT)


def of_type(k: int, lo=None, hi=None, lo_open=False, hi_open=False) -> Range:
    """The range of a type: the ends of its comparisons, an open end moved to the nearest value
    past it that the type holds (Rule range-rules, the row for the range of a type)."""
    w = whole(k)
    if lo is None:
        lo = w[0]
    elif lo_open:
        lo = (
            math.floor(lo) + 1
            if k == 0
            else (math.nextafter(float(lo), math.inf) if k >= 2 else lo)
        )
    if hi is None:
        hi = w[1]
    elif hi_open:
        hi = (
            math.ceil(hi) - 1
            if k == 0
            else (math.nextafter(float(hi), -math.inf) if k >= 2 else hi)
        )
    if k == 0:
        lo, hi = math.ceil(lo), math.floor(hi)
    elif k >= 2:
        lo, hi = num.to_real(lo), num.to_real(hi)
    return (num.clamp(lo), num.clamp(hi))


def holds(r: Range, x) -> bool:
    return Fraction(r[0]) <= Fraction(x) <= Fraction(r[1])


def inside(r: Range, outer: Range) -> bool:
    return Fraction(outer[0]) <= Fraction(r[0]) and Fraction(r[1]) <= Fraction(outer[1])


def hull(*rs: Range) -> Range:
    lo = min((r[0] for r in rs), key=Fraction)
    hi = max((r[1] for r in rs), key=Fraction)
    return (lo, hi)


def meet(a: Range, b: Range) -> Range:
    """The part that two ranges share."""
    lo = max(a[0], b[0], key=Fraction)
    hi = min(a[1], b[1], key=Fraction)
    return (lo, hi)


def neg(a: Range) -> Range:
    return (num.neg(a[1]), num.neg(a[0]))


def add(*rs: Range) -> Range:
    return (num.add(*(r[0] for r in rs)), num.add(*(r[1] for r in rs)))


def sub(first: Range, *rest: Range) -> Range:
    if not rest:
        return neg(first)
    return (num.sub(first[0], *(r[1] for r in rest)), num.sub(first[1], *(r[0] for r in rest)))


def mul(*rs: Range) -> Range:
    products = [()]
    for r in rs:
        products = [p + (e,) for p in products for e in r]
    values = [num.mul(*p) for p in products]
    return (min(values, key=Fraction), max(values, key=Fraction))


def div(a: Range, b: Range) -> tuple[Range, bool]:
    """The range of A / B, and whether the call may evaluate to none, which it does where B is 0."""
    if holds(b, 0):
        k = max(num.kind(a[0]), num.kind(b[0]), 1)
        if num.kind(b[0]) == 0 and num.kind(b[1]) == 0:
            # An int divisor that may be 0: where it is not 0 it is at least 1 or at most -1,
            # and where it is 0 the call is none (Rule range-rules).
            sides = [s for s in ((b[0], -1), (1, b[1])) if s[0] <= s[1]]
            if not sides:
                return whole(k), True
            values = [num.div(x, y) for x in a for lo, hi in sides for y in (lo, hi)]
            if len(sides) == 2:
                values += [num.div(x, y) for x in a for y in (-1, 1)]
            return (min(values, key=Fraction), max(values, key=Fraction)), True
        return whole(k), True
    values = [num.div(x, y) for x in a for y in b]
    return (min(values, key=Fraction), max(values, key=Fraction)), False


def mod(a: Range, b: Range) -> tuple[Range, bool]:
    k = max(num.kind(a[0]), num.kind(b[0]))
    zero = 0.0 if k >= 2 else 0
    if k == 0 and b[0] > 0:
        # Two ints: the largest is one below the divisor.
        return (0, b[1] - 1), False
    lo = min(zero, b[0], key=Fraction)
    hi = max(zero, b[1], key=Fraction)
    return (lo, hi), holds(b, 0)


def absolute(a: Range) -> Range:
    if holds(a, 0):
        zero = 0.0 if num.kind(a[0]) >= 2 else 0
        return (zero, max(num.neg(a[0]), a[1], key=Fraction))
    ends = sorted((num.absolute(a[0]), num.absolute(a[1])), key=Fraction)
    return (ends[0], ends[1])


def power(a: Range, b: Range, b_known: int | None) -> tuple[Range, bool]:
    """The range of A to the power B, and whether it may evaluate to none (Rule range-rules, the
    row for (^ A B))."""
    k = max(num.kind(a[0]), num.kind(b[0]))
    if b_known is not None:
        n = b_known
        if holds(a, 0) and n < 0:
            return whole(max(k, 1)), True
        values = [num.power(a[0], n), num.power(a[1], n)]
        if holds(a, 0) and n > 0:
            values.append(0)
        values = [v for v in values if v is not None]
        return (min(values, key=Fraction), max(values, key=Fraction)), False
    lo_a = Fraction(a[0])
    if k <= 1 and num.kind(b[0]) == 0 and Fraction(b[0]) >= 0 and lo_a < 0:
        # A negative int or ratio to an int power that is never negative: the sign may go either
        # way, and the size is at most the largest base to the largest exponent.
        top = max(num.absolute(a[0]), num.absolute(a[1]), key=Fraction)
        m = num.power(top, b[1]) if Fraction(top) >= 1 else 1
        return (num.neg(m), m), False
    if lo_a > 0 or lo_a == 0 and Fraction(b[0]) >= 0:
        values = [num.power(x, y) for x in a for y in b]
        values = [v for v in values if v is not None]
        none = lo_a == 0 and Fraction(b[0]) < 0
        return (min(values, key=Fraction), max(values, key=Fraction)), none
    return whole(max(k, 2)), True


FLIPPED = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "=": "=", "!=": "!="}
NEGATED = {"<": ">=", "<=": ">", ">": "<=", ">=": "<", "=": "!=", "!=": "="}


def narrow(op: str, r: Range, c, k: int) -> Range | None:
    """The part of the range r of a name N of kind k (0 int, 1 ratio, 2 real) for which (OP N c)
    holds, or None when no value of r makes it hold (Rule if-narrowing)."""
    lo, hi = Fraction(r[0]), Fraction(r[1])
    cf = Fraction(c)
    if k == 0:
        ints = {
            "<": (lo, min(hi, math.ceil(cf) - 1)),
            "<=": (lo, min(hi, math.floor(cf))),
            ">": (max(lo, math.floor(cf) + 1), hi),
            ">=": (max(lo, math.ceil(cf)), hi),
        }
        if op in ints:
            a, b = ints[op]
            a, b = math.ceil(a), math.floor(b)
            return (a, b) if a <= b else None
        if op == "=":
            return (int(cf), int(cf)) if cf.denominator == 1 and lo <= cf <= hi else None
        # !=: an end that equals c moves one int inside.
        a, b = math.ceil(lo), math.floor(hi)
        if a == cf:
            a += 1
        if b == cf:
            b -= 1
        return (a, b) if a <= b else None
    if k == 1:
        if op in ("<", "<="):
            part = (r[0], min(hi, cf))
        elif op in (">", ">="):
            part = (max(lo, cf), r[1])
        elif op == "=":
            return (c, c) if lo <= cf <= hi else None
        else:
            return None if lo == hi == cf else r
        return part if Fraction(part[0]) <= Fraction(part[1]) else None
    x = float(c)
    if op == "<=":
        part = (r[0], min(float(r[1]), x))
    elif op == ">=":
        part = (max(float(r[0]), x), r[1])
    elif op == "<":
        part = (r[0], min(float(r[1]), math.nextafter(x, -math.inf)))
    elif op == ">":
        part = (max(float(r[0]), math.nextafter(x, math.inf)), r[1])
    elif op == "=":
        return (x, x) if lo <= Fraction(x) <= hi else None
    else:
        if lo == hi == Fraction(x):
            return None
        a, b = float(r[0]), float(r[1])
        if a == x:
            a = math.nextafter(a, math.inf)
        if b == x:
            b = math.nextafter(b, -math.inf)
        part = (a, b)
    return part if Fraction(part[0]) <= Fraction(part[1]) else None
