"""The numbers of evaluation (docs/spec/evaluation.md), which the fold step uses for values and the
prove step for the ends of ranges (Rule ranges).

An int is a Python int, a ratio a Fraction, a real a float (binary64) and a complex a complex. Ints
and ratios are exact. A real is the binary64 number nearest to the exact value (Rule
correctly-rounded-reals): Python's +, -, *, / and math.sqrt round that way. Every result is clamped
to the number limit (Rule number-limit). A function that evaluates to none returns None."""

from __future__ import annotations

import math
from fractions import Fraction

LIMIT = 10**150
REAL_LIMIT = 1e150

Number = int | Fraction | float | complex


def kind(x: Number) -> int:
    """0 for an int, 1 for a ratio, 2 for a real and 3 for a complex (Rule number-types)."""
    if isinstance(x, bool):
        raise TypeError(x)
    if isinstance(x, int):
        return 0
    if isinstance(x, Fraction):
        return 1
    if isinstance(x, float):
        return 2
    return 3


def ratio(x: int | Fraction) -> int | Fraction:
    """A ratio in lowest terms, which is an int when its denominator is 1."""
    x = Fraction(x)
    return x.numerator if x.denominator == 1 else x


def to_real(x: Number) -> float:
    """The real nearest to an int or a ratio, ties to the real whose last bit is 0."""
    if isinstance(x, float):
        return x
    if isinstance(x, Fraction):
        return x.numerator / x.denominator if abs(x) < 2**1023 else float(x)
    return float(x)


def clamp(x: Number) -> Number:
    """The number limit (Rule number-limit)."""
    k = kind(x)
    if k == 3:
        return complex(clamp(x.real), clamp(x.imag))
    if k == 2:
        if math.isnan(x):
            return x
        return max(-REAL_LIMIT, min(REAL_LIMIT, x))
    if x > LIMIT:
        return LIMIT
    if x < -LIMIT:
        return -LIMIT
    return x


def _common(args: tuple[Number, ...]) -> tuple[int, tuple[Number, ...]]:
    """The broadest kind of the arguments, and each argument brought to it (Rule
    exact-numbers-to-reals): an int or a ratio becomes the nearest real beside a real or a
    complex."""
    top = max(kind(a) for a in args)
    if top >= 2:
        args = tuple(to_real(a) if kind(a) < 2 else a for a in args)
    if top == 3:
        args = tuple(complex(a) for a in args)
    return top, args


def _exact_real(x: Fraction) -> float:
    """An exact number rounded once to a binary64 number, the number limit past its range."""
    try:
        return float(x)
    except OverflowError:
        return REAL_LIMIT if x > 0 else -REAL_LIMIT


def add(*args: Number) -> Number:
    top, args = _common(args)
    if top <= 1:
        return clamp(ratio(sum(Fraction(a) for a in args)))
    if top == 2 and all(math.isfinite(a) for a in args):
        # The exact sum, rounded once (Rule correctly-rounded-reals).
        return clamp(_exact_real(sum(Fraction(a) for a in args)))
    total = args[0]
    for a in args[1:]:
        total = total + a
    return clamp(total)


def sub(*args: Number) -> Number:
    if len(args) == 1:
        return clamp(-args[0])
    top, args = _common(args)
    if top <= 1:
        return clamp(ratio(Fraction(args[0]) - sum(Fraction(a) for a in args[1:])))
    if top == 2 and all(math.isfinite(a) for a in args):
        # The exact difference, rounded once (Rule correctly-rounded-reals).
        return clamp(_exact_real(Fraction(args[0]) - sum(Fraction(a) for a in args[1:])))
    total = args[0]
    for a in args[1:]:
        total = total - a
    return clamp(total)


def mul(*args: Number) -> Number:
    top, args = _common(args)
    if top <= 1:
        out = Fraction(1)
        for a in args:
            out *= a
        return clamp(ratio(out))
    if top == 2 and all(math.isfinite(a) for a in args):
        # The exact product, rounded once (Rule correctly-rounded-reals).
        out = Fraction(1)
        for a in args:
            out *= Fraction(a)
        return clamp(_exact_real(out))
    total = args[0]
    for a in args[1:]:
        total = total * a
    return clamp(total)


def div(a: Number, b: Number) -> Number | None:
    if b == 0:
        return None
    top, (a, b) = _common((a, b))
    if top <= 1:
        return clamp(ratio(Fraction(a) / Fraction(b)))
    return clamp(a / b)


def mod(a: Number, b: Number) -> Number | None:
    """A - B × ⌊A / B⌋, with the sign of B."""
    if b == 0 or kind(a) == 3 or kind(b) == 3:
        return None
    top, (a, b) = _common((a, b))
    if top <= 1:
        return clamp(ratio(Fraction(a) % Fraction(b)))
    return clamp(math.fmod(a, b) + (b if math.fmod(a, b) * b < 0 else 0.0))


def neg(a: Number) -> Number:
    return clamp(-a)


def absolute(a: Number) -> Number:
    if kind(a) == 3:
        return clamp(math.hypot(a.real, a.imag))
    return clamp(abs(a))


def power(a: Number, b: Number) -> Number | None:
    """A to the power B (Rule number-result-types): exact for an int or a ratio to an int power."""
    if kind(a) <= 1 and kind(b) == 0:
        if a == 0 and b < 0:
            return None
        if abs(b) > 10_000 and abs(a) not in (0, 1):
            big = abs(Fraction(a)) > 1
            sign = -1 if a < 0 and b % 2 == 1 else 1
            return clamp(sign * LIMIT if (big and b > 0) or (not big and b < 0) else Fraction(0))
        return clamp(ratio(Fraction(a) ** b))
    top, (a, b) = _common((a, b))
    if top == 3:
        if a == 0:
            return None if b.real <= 0 else 0j
        if a.imag == 0 and b.imag == 0 and b.real == int(b.real) and a.real != 0:
            # A real to a whole power, worked out exactly and then clamped part by part.
            v = power(a.real, int(b.real))
            return complex(clamp(to_real(v)), 0.0) if v is not None else None
        try:
            return clamp(a**b)
        except OverflowError:
            return complex(REAL_LIMIT, 0.0)
    if a == 0 and b < 0:
        return None
    if a < 0 and b != int(b):
        return None
    try:
        return clamp(math.pow(a, b))
    except OverflowError:
        return REAL_LIMIT if a > 0 or int(b) % 2 == 0 else -REAL_LIMIT


def sqrt(a: Number) -> float | None:
    a = to_real(a) if kind(a) < 3 else a
    if isinstance(a, complex) or a < 0:
        return None
    return math.sqrt(a)


def less(a: Number, b: Number) -> bool:
    """a < b, compared exactly."""
    return Fraction(a) < Fraction(b)
