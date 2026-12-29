"""The functions on reals, correctly rounded (Rule correctly-rounded-reals): each result is the
binary64 number nearest to the exact value. web/src/correct.ts computes the same functions for the
runtime.

A value is worked out in fixed point, as a whole number of units of 2^-w with a bound on its error.
When both ends of that interval round to one binary64 number, that number is the result. Otherwise w
is doubled. The exact value of a transcendental function at a rational argument other than the ones
tested for below is never halfway between two binary64 numbers, so this ends."""

from __future__ import annotations

import math
from collections.abc import Callable
from fractions import Fraction

# A value v and a bound e on its error, both in units of 2^-w for the w at hand.
Approx = tuple[int, int]
# The two ends of an interval that holds the exact value, or None when w is too small to tell.
Ends = tuple[Fraction, Fraction] | None

START = 96
# With this many correct bits and no decision, the value is a binary64 number or halfway between
# two.
DECIDED = 1200


def nearest(x: Fraction) -> float:
    """The binary64 number nearest to an exact number, ties to the even one."""
    try:
        return float(x)
    except OverflowError:
        return math.inf if x > 0 else -math.inf


def rounded(ends: Callable[[int], Ends]) -> float:
    """The binary64 number nearest to the value that ends brackets more and more closely."""
    w = START
    while True:
        found = ends(w)
        if found is not None:
            lo, hi = found
            a, b = nearest(lo), nearest(hi)
            if a == b:
                return a + 0.0
            middle = (lo + hi) / 2
            if middle != 0 and (hi - lo) * 2**DECIDED < abs(middle):
                # The exact value is the simplest number of the interval, with few bits.
                k = 600 - _log2(middle)
                return nearest(Fraction(round(middle * Fraction(2) ** k)) / Fraction(2) ** k) + 0.0
        w *= 2


def _log2(x: Fraction) -> int:
    return abs(x.numerator).bit_length() - x.denominator.bit_length()


def _fixed(x: Fraction, w: int) -> int:
    return (x.numerator << w) // x.denominator


def _ends(a: Approx, w: int) -> Ends:
    v, e = a
    return Fraction(v - e, 1 << w), Fraction(v + e, 1 << w)


# Constants and series ----------------------------------------------------------------------------

_pis: dict[int, int] = {}
_ln2s: dict[int, int] = {}


def _atan_inverse(k: int, w: int) -> int:
    """atan(1 / k), off by less than 2 units for each term."""
    power = (1 << w) // k
    total, j, sign = 0, 1, 1
    while power:
        total += sign * (power // j)
        power //= k * k
        j += 2
        sign = -sign
    return total


def pi(w: int) -> int:
    """π in units of 2^-w, off by less than 1."""
    if w not in _pis:
        g = w + 32
        _pis[w] = (16 * _atan_inverse(5, g) - 4 * _atan_inverse(239, g)) >> 32
    return _pis[w]


def ln2(w: int) -> int:
    """ln 2 in units of 2^-w, off by less than 1."""
    if w not in _ln2s:
        g = w + 32
        power, total, j = (1 << g) // 3, 0, 1
        while power:
            total += power // j
            power //= 9
            j += 2
        _ln2s[w] = (2 * total) >> 32
    return _ln2s[w]


def _sin_cos_small(t: int, e: int, w: int) -> tuple[int, int, int]:
    """sin and cos of an angle from -1 to 1, with one bound on the error of both."""
    sums, term, j = [0, 0], 1 << w, 0
    while term not in (0, -1):
        sums[j % 2] += term if j % 4 < 2 else -term
        j += 1
        term = (term * t >> w) // j
    return sums[1], sums[0], e + 3 * j + 3


def sin_cos(x: Approx, w: int) -> tuple[int, int, int]:
    """sin and cos of an angle in radians."""
    v, e = x
    half = pi(w + 64)
    # The angle less the nearest multiple of π / 2.
    k = ((v << 66) + half) // (2 * half)
    t = ((v << 65) - k * half) >> 65
    s, c, error = _sin_cos_small(t, e + 2 + (abs(k) >> 64), w)
    return (*[(s, c), (c, -s), (-s, -c), (-c, s)][k % 4], error)


def _angle(x: Fraction, w: int) -> tuple[int, int, int, int]:
    """sin and cos of x radians, their error, and the bits after the point that they have."""
    # More bits for a large angle, so that what is left of it after the turns is as close.
    g = w + max(_log2(x), 0) + 8 if x else w
    s, c, e = sin_cos((_fixed(x, g), 1), g)
    return s, c, e, g


def _degrees(x: Fraction, w: int) -> tuple[int, int, int, int]:
    """sin and cos of x degrees, their error, and the bits after the point that they have."""
    k = round(x / 90)
    t = _fixed((x - 90 * k) * pi(w + 16) / 180, 0) >> 16
    s, c, e = _sin_cos_small(t, 2, w)
    return (*[(s, c), (c, -s), (-s, -c), (-c, s)][k % 4], e, w)


def _divided(a: int, b: int, e: int, one: bool = False) -> Ends:
    """The ends of a / b, for two values with the same error e, or of 1 / b in units of b."""
    if abs(b) <= e:
        return None
    if b < 0:
        a, b = -a, -b
    ea = 0 if one else e
    ends = [Fraction(n, d) for n in (a - ea, a + ea) for d in (b - e, b + e)]
    return min(ends), max(ends)


def atan2(y: Approx, x: Approx, w: int) -> Approx:
    """The angle of [x y], whose length is not below 2^(w - 1)."""
    (vy, ey), (vx, ex) = y, x
    ay, ax = abs(vy), abs(vx)
    steep = ay > ax
    if steep:
        ay, ax = ax, ay
    z = (ay << w) // ax
    # The larger of the two is at least 0.35, so the ratio is off by at most this.
    e = 6 * (ey + ex) + 2
    halvings = 0
    while z >> (w - 4):
        # atan z = 2 atan(z / (1 + √(1 + z²)))
        root = math.isqrt((1 << 2 * w) + z * z)
        z = (z << w) // ((1 << w) + root)
        e = e // 2 + 2
        halvings += 1
    z2, power, total, j = (z * z) >> w, z, 0, 1
    while power:
        total += power // j if j % 4 == 1 else -(power // j)
        power = (power * z2) >> w
        j += 2
    v, e = total << halvings, (e + 2 * j) << halvings
    p = pi(w)
    if steep:
        v, e = p // 2 - v, e + 2
    if vx < 0:
        v, e = p - v, e + 1
    return (-v if vy < 0 else v), e


def ln(x: Fraction, w: int) -> Approx:
    """The natural logarithm of an exact number above 0."""
    k = _log2(x)
    y = x / Fraction(2) ** k
    if y > Fraction(3, 2):
        y, k = y / 2, k + 1
    if y < Fraction(3, 4):
        y, k = y * 2, k - 1
    z = _fixed((y - 1) / (y + 1), w)
    z2, power, total, j = (z * z) >> w, z, 0, 1
    while power not in (0, -1):
        total += power // j
        power = (power * z2) >> w
        j += 2
    return 2 * total + k * ln2(w), 4 * j + abs(k) + 4


def exp(x: Approx, w: int) -> tuple[int, int, int]:
    """e^x as (v, e, n), for the value v × 2^n with the error e."""
    v, e = x
    one = 1 << w
    n = (2 * v + ln2(w)) // (2 * ln2(w))
    r = v - n * ln2(w)
    term, total, j = one, 0, 0
    while term not in (0, -1):
        total += term
        j += 1
        term = (term * r >> w) // j
    return total, 2 * (e + abs(n) + 1) + 3 * j + 3, n


# The functions -----------------------------------------------------------------------------------


def _exact(x: float) -> Fraction:
    return Fraction(x)


def sin(x: float) -> float:
    if x == 0:
        return 0.0
    q = _exact(x)

    def ends(w):
        s, _, e, g = _angle(q, w)
        return _ends((s, e), g)

    return rounded(ends)


def cos(x: float) -> float:
    if x == 0:
        return 1.0
    q = _exact(x)

    def ends(w):
        _, c, e, g = _angle(q, w)
        return _ends((c, e), g)

    return rounded(ends)


def _quotient(angle: Callable, x: float, over: str, under: str) -> float:
    q = _exact(x)

    def ends(w):
        s, c, e, g = angle(q, w)
        value = {"sin": s, "cos": c, "one": 1 << g}
        return _divided(value[over], value[under], e, over == "one")

    return rounded(ends)


def tan(x: float) -> float:
    return 0.0 if x == 0 else _quotient(_angle, x, "sin", "cos")


def cot(x: float) -> float | None:
    return None if x == 0 else _quotient(_angle, x, "cos", "sin")


def sec(x: float) -> float:
    return 1.0 if x == 0 else _quotient(_angle, x, "one", "cos")


def csc(x: float) -> float | None:
    return None if x == 0 else _quotient(_angle, x, "one", "sin")


# By Niven's theorem, the sine of a rational number of degrees is rational only at the multiples of
# 30, and its tangent only at those of 45.
_HALVES = {0: (0, 2), 30: (1, None), 60: (None, 1), 90: (2, 0)}


def halves(x: Fraction) -> tuple[int | None, int | None]:
    """Twice the sine and twice the cosine of x degrees, each when it is a whole number."""
    r = x % 360
    s, c = _HALVES.get(r % 90, (None, None))
    for _ in range(int(r // 90)):
        s, c = c, None if s is None else -s
    return s, c


def sind(x: float) -> float:
    q = _exact(x)
    if (s := halves(q)[0]) is not None:
        return s / 2

    def ends(w):
        s, _, e, g = _degrees(q, w)
        return _ends((s, e), g)

    return rounded(ends)


def cosd(x: float) -> float:
    q = _exact(x)
    if (c := halves(q)[1]) is not None:
        return c / 2

    def ends(w):
        _, c, e, g = _degrees(q, w)
        return _ends((c, e), g)

    return rounded(ends)


def tand(x: float) -> float | None:
    q = _exact(x)
    if q % 45 == 0:
        return (0.0, 1.0, None, -1.0)[int(q % 180) // 45]
    return _quotient(_degrees, x, "sin", "cos")


def cotd(x: float) -> float | None:
    q = _exact(x)
    if q % 45 == 0:
        return (None, 1.0, 0.0, -1.0)[int(q % 180) // 45]
    return _quotient(_degrees, x, "cos", "sin")


def secd(x: float) -> float | None:
    c = halves(_exact(x))[1]
    if c is not None:
        return 2 / c if c else None
    return _quotient(_degrees, x, "one", "cos")


def cscd(x: float) -> float | None:
    s = halves(_exact(x))[0]
    if s is not None:
        return 2 / s if s else None
    return _quotient(_degrees, x, "one", "sin")


def polar(r: float, a: float) -> tuple[float, float]:
    """The point [r × cos a° , r × sin a°]."""
    radius, q = _exact(r), _exact(a)
    out = []
    for part, twice in enumerate(reversed(halves(q))):
        if twice is not None or radius == 0:
            out.append(nearest(radius * (twice or 0) / 2) + 0.0)
            continue

        def ends(w, part=part):
            s, c, e, g = _degrees(q, w)
            lo, hi = _ends((s if part else c, e), g)
            return (radius * lo, radius * hi) if radius > 0 else (radius * hi, radius * lo)

        out.append(rounded(ends))
    return out[0], out[1]


def _root(x: Fraction, w: int) -> Approx:
    """The square root of an exact number from 0 up."""
    return math.isqrt(_fixed(x, 2 * w)), 2


def _of(x: Fraction, w: int) -> Approx:
    return _fixed(x, w), 1


# Each inverse function is the angle of a point: its y and its x, as functions of w.
def _inverse(name: str, x: Fraction) -> tuple[Callable, Callable]:
    side = 1 - x * x
    if name == "asin":
        return lambda w: _of(x, w), lambda w: _root(side, w)
    if name == "acos":
        return lambda w: _root(side, w), lambda w: _of(x, w)
    # atan and acot of a large number: the point is brought to a length near 1.
    size = max(abs(x), Fraction(1))
    if name == "atan":
        return lambda w: _of(x / size, w), lambda w: _of(1 / size, w)
    return lambda w: _of(1 / size, w), lambda w: _of(x / size, w)


def _radians(name: str, x: Fraction) -> float:
    y_of, x_of = _inverse(name, x)
    return rounded(lambda w: _ends(atan2(y_of(w), x_of(w), w), w))


def _in_degrees(y_of: Callable, x_of: Callable) -> float:
    def ends(w):
        v, e = atan2(y_of(w), x_of(w), w)
        p = pi(w)
        found = [Fraction(180 * a, b) for a in (v - e, v + e) for b in (p - 1, p + 1)]
        lo, hi = min(found), max(found)
        return (lo + 360, hi + 360) if v < 0 else (lo, hi)

    v = rounded(ends)
    # The angle just below 360 rounds to 360, which is 0 in the interval of an angle.
    return 0.0 if v >= 360 else v


def asin(x: float) -> float | None:
    return None if abs(x) > 1 else 0.0 if x == 0 else _radians("asin", _exact(x))


def acos(x: float) -> float | None:
    return None if abs(x) > 1 else 0.0 if x == 1 else _radians("acos", _exact(x))


def atan(x: float) -> float:
    return 0.0 if x == 0 else _radians("atan", _exact(x))


def acot(x: float) -> float:
    return _radians("acot", _exact(x))


def asec(x: float) -> float | None:
    return None if abs(x) < 1 else 0.0 if x == 1 else _radians("acos", 1 / _exact(x))


def acsc(x: float) -> float | None:
    return None if abs(x) < 1 else _radians("asin", 1 / _exact(x))


_ASIND = {Fraction(k, 2): d for k, d in ((0, 0.0), (1, 30.0), (-1, 330.0), (2, 90.0), (-2, 270.0))}
_ACOSD = {Fraction(k, 2): d for k, d in ((2, 0.0), (1, 60.0), (0, 90.0), (-1, 120.0), (-2, 180.0))}
_ATAND = {Fraction(k): d for k, d in ((0, 0.0), (1, 45.0), (-1, 315.0))}
_ACOTD = {Fraction(k): d for k, d in ((0, 90.0), (1, 45.0), (-1, 135.0))}


def _known_degrees(table: dict, name: str, x: Fraction) -> float:
    return table[x] if x in table else _in_degrees(*_inverse(name, x))


def asind(x: float) -> float | None:
    return None if abs(x) > 1 else _known_degrees(_ASIND, "asin", _exact(x))


def acosd(x: float) -> float | None:
    return None if abs(x) > 1 else _known_degrees(_ACOSD, "acos", _exact(x))


def atand(x: float) -> float:
    return _known_degrees(_ATAND, "atan", _exact(x))


def acotd(x: float) -> float:
    return _known_degrees(_ACOTD, "acot", _exact(x))


def asecd(x: float) -> float | None:
    return None if abs(x) < 1 else _known_degrees(_ACOSD, "acos", 1 / _exact(x))


def acscd(x: float) -> float | None:
    return None if abs(x) < 1 else _known_degrees(_ASIND, "asin", 1 / _exact(x))


def arg(x: float, y: float) -> float | None:
    """The angle of [x y] in degrees, from 0 up to 360, and None at [0 0]."""
    a, b = _exact(x), _exact(y)
    size = max(abs(a), abs(b))
    if size == 0:
        return None
    if a == 0 or b == 0 or abs(a) == abs(b):
        turns = {(1, 0): 0, (1, 1): 45, (0, 1): 90, (-1, 1): 135, (-1, 0): 180}
        turns |= {(-1, -1): 225, (0, -1): 270, (1, -1): 315}
        return float(turns[int(a / size), int(b / size)])
    return _in_degrees(lambda w: _of(b / size, w), lambda w: _of(a / size, w))


def root(x: Fraction) -> float:
    """The square root of an exact number from 0 up."""
    if x == 0:
        return 0.0
    n, d = math.isqrt(x.numerator), math.isqrt(x.denominator)
    if n * n == x.numerator and d * d == x.denominator:
        return nearest(Fraction(n, d))

    def ends(w):
        # As many bits for a small number as for a large one.
        g = w + max(-_log2(x), 0)
        return _ends(_root(x, g), g)

    return rounded(ends)


def hypot(x: float, y: float) -> float:
    return root(_exact(x) ** 2 + _exact(y) ** 2)


def dist(ax: float, ay: float, bx: float, by: float) -> float:
    return root((_exact(bx) - _exact(ax)) ** 2 + (_exact(by) - _exact(ay)) ** 2)


def to_degrees(x: float) -> float:
    q = _exact(x)
    if q == 0:
        return 0.0

    def ends(w):
        p = pi(w)
        a, b = 180 * q * (1 << w) / (p - 1), 180 * q * (1 << w) / (p + 1)
        return min(a, b), max(a, b)

    return rounded(ends)


def to_radians(x: float) -> float:
    q = _exact(x)
    if q == 0:
        return 0.0

    def ends(w):
        p = pi(w)
        a, b = q * (p - 1) / (180 << w), q * (p + 1) / (180 << w)
        return min(a, b), max(a, b)

    return rounded(ends)


def log(x: float, base: float | None = None) -> float | None:
    if x <= 0 or base is not None and (base <= 0 or base == 1):
        return None
    if x == 1:
        return 0.0
    q = _exact(x)
    if base is None:
        return rounded(lambda w: _ends(ln(q, w), w))
    b = _exact(base)

    def ends(w):
        (n, en), (d, ed) = ln(q, w), ln(b, w)
        return _divided(n, d, max(en, ed))

    return rounded(ends)


def _scaled(v: int, e: int, w: int, n: int) -> Ends:
    unit = Fraction(2) ** (n - w)
    return (v - e) * unit, (v + e) * unit


def e_to(x: float) -> float:
    """e^x, which is infinite above the largest binary64 number."""
    if x == 0:
        return 1.0
    if x > 710:
        return math.inf
    if x < -800:
        return 0.0
    q = _exact(x)

    def ends(w):
        v, e, n = exp((_fixed(q, w), 1), w)
        return _scaled(v, e, w, n)

    return rounded(ends)


# A power past this many bits is past the number limit, or too close to 0 for a binary64 number.
FAR = 1200


def power(a: float, b: float) -> float | None:
    """a^b, infinite above the largest binary64 number, and None where it is undefined."""
    if a == 0:
        return None if b < 0 else 1.0 if b == 0 else 0.0
    whole = b == math.floor(b)
    if a < 0 and not whole:
        return None
    if a == 1 or b == 0:
        return 1.0
    x, y = _exact(a), _exact(b)
    negative = a < 0 and int(b) % 2 == 1
    if a == -1:
        return -1.0 if negative else 1.0
    bits = math.log2(abs(a)) * b
    if abs(bits) > FAR:
        size = math.inf if bits > 0 else 0.0
        return -size if negative else size
    if whole and abs(b) <= 2000:
        return nearest(x ** int(b)) + 0.0

    def ends(w):
        g = w + 16
        v, e = ln(abs(x), g)
        v, e, n = exp((_fixed(y * v, 0), int(abs(y) * e) + 2), g)
        return _scaled(v, e, g, n)

    v = rounded(ends)
    return -v if negative else v


def complex_power(a: complex, b: complex) -> complex | None:
    """a^b for complex numbers, by its principal value."""
    if a == 0:
        return 0j if b.real > 0 else 1 + 0j if b == 0 else None
    if b.imag == 0 and b.real == math.floor(b.real) and abs(b.real) <= 200:
        return _whole_power(a, int(b.real))
    ar, ai, br, bi = (_exact(v) for v in (a.real, a.imag, b.real, b.imag))
    square = ar * ar + ai * ai
    size = max(abs(ar), abs(ai))

    def parts(w):
        # The logarithm of the length of the result and its angle.
        g = w + 32 + max(_log2(max(abs(br), abs(bi), Fraction(1))), 0)
        length2, el = ln(square, g)
        t, et = atan2(_of(ai / size, g), _of(ar / size, g), g)
        e = int((abs(br) + abs(bi)) * (el + et)) + 4
        length = _fixed(br * length2 / 2 - bi * t, 0)
        angle = _fixed(bi * length2 / 2 + br * t, 0)
        return (length, e), (angle, e), g

    rough = parts(START)
    if abs(rough[0][0] >> rough[2]) > FAR:
        if rough[0][0] < 0:
            return 0j
        s, c, _ = sin_cos(rough[1], rough[2])
        return complex(math.copysign(math.inf, c), math.copysign(math.inf, s))

    def ends(w, part):
        length, angle, g = parts(w)
        v, e, n = exp(length, g)
        s, c, es = sin_cos(angle, g)
        lo, hi = _scaled(v, e, g, n)
        t = s if part else c
        found = [x * Fraction(y, 1 << g) for x in (lo, hi) for y in (t - es, t + es)]
        return min(found), max(found)

    # A part that is exactly 0 is never told from 0 by more bits, so it is tested for first.
    on_axis = ai == 0 or ar == 0 or abs(ar) == abs(ai)
    zero = [False, br == 0 and square == 1]
    if on_axis and (bi == 0 or square == 1):
        eighths = {(1, 0): 0, (1, 1): 1, (0, 1): 2, (-1, 1): 3, (-1, 0): 4}
        eighths |= {(-1, -1): -3, (0, -1): -2, (1, -1): -1}
        turn = br * eighths[int(ar / size), int(ai / size)] % 8
        zero = [turn in (2, 6), turn in (0, 4)]
    re, im = (0.0 if zero[p] else rounded(lambda w, p=p: ends(w, p)) for p in (0, 1))
    return complex(re, im)


def _whole_power(a: complex, n: int) -> complex:
    re, im = Fraction(1), Fraction(0)
    x, y = _exact(a.real), _exact(a.imag)
    for _ in range(abs(n)):
        re, im = re * x - im * y, re * y + im * x
    if n < 0:
        d = re * re + im * im
        re, im = re / d, -im / d
    return complex(nearest(re), nearest(im))
