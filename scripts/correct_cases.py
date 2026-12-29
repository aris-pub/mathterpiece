"""Writes tests/shared/correct.json: arguments of the functions on reals, each with the binary64
number nearest to the exact value (Rule correctly-rounded-reals), worked out with 2,600 bits by
mpmath.

    uv run --with mpmath python scripts/correct_cases.py

The tests of the compiler and of the runtime both compare their functions with these cases. An
optional number gives how many cases each function gets."""

import json
import math
import random
import sys
from pathlib import Path

from mpmath import mp, mpc, mpf

mp.prec = 2600
DEGREE = mp.pi / 180
OUT = Path(__file__).parent.parent / "tests" / "shared" / "correct.json"
R = random.Random(20261228)


def unit() -> float:
    near = [1 - 2.0 ** -R.randint(1, 53), 2.0 ** -R.randint(1, 60), R.uniform(0, 1)]
    return R.choice([*near, 1.0, 0.5, 0.0, 10 ** -R.uniform(1, 100)]) * R.choice([1, -1])


def outside() -> float:
    sizes = [1 + 2.0 ** -R.randint(1, 52), R.uniform(1, 10), 10 ** R.uniform(0, 150), 1.0, 2.0]
    return R.choice(sizes) * R.choice([1, -1])


def anywhere() -> float:
    sizes = [R.uniform(0, 10), R.uniform(0, 1e4), 10 ** R.uniform(-150, 150)]
    return R.choice([*sizes, float(R.randint(0, 1440)), R.randint(0, 3000) / 4]) * R.choice([1, -1])


def small() -> float:
    return R.choice([R.uniform(-3, 3), float(R.randint(-6, 6)), R.randint(-12, 12) / 4])


def zero(v):
    """0 for a value that differs from 0 only by the rounding of π."""
    return mpf(0) if abs(v) < mpf(2) ** -2000 else v


def over(a, b):
    return None if zero(b) == 0 else zero(a) / b


def turned(v):
    return v + 360 if v < 0 else v


def power(a: float, b: float):
    if a == 0:
        return None if b < 0 else mpf(1 if b == 0 else 0)
    if a < 0 and b != math.floor(b):
        return None
    return mp.power(mpf(a), int(b) if b == math.floor(b) else mpf(b))


def complex_power(a, b, c, d):
    if a == 0 and b == 0:
        return None if c <= 0 else [mpf(0), mpf(0)]
    if d == 0 and c == math.floor(c):
        v = mpc(a, b) ** int(c)
    else:
        v = mp.exp(mpc(c, d) * mp.log(mpc(a, b)))
    return [zero(v.real), zero(v.imag)]


def trig(f):
    return lambda x: f(mp.sin(mpf(x) * DEGREE), mp.cos(mpf(x) * DEGREE))


FUNCTIONS = {
    "sin": (mp.sin, [anywhere]),
    "cos": (mp.cos, [anywhere]),
    "tan": (mp.tan, [anywhere]),
    "cot": (lambda x: None if x == 0 else mp.cot(x), [anywhere]),
    "sec": (mp.sec, [anywhere]),
    "csc": (lambda x: None if x == 0 else mp.csc(x), [anywhere]),
    "sind": (trig(lambda s, c: zero(s)), [anywhere]),
    "cosd": (trig(lambda s, c: zero(c)), [anywhere]),
    "tand": (trig(over), [anywhere]),
    "cotd": (trig(lambda s, c: over(c, s)), [anywhere]),
    "secd": (trig(lambda s, c: over(mpf(1), c)), [anywhere]),
    "cscd": (trig(lambda s, c: over(mpf(1), s)), [anywhere]),
    "asin": (mp.asin, [unit]),
    "acos": (mp.acos, [unit]),
    "atan": (mp.atan, [anywhere]),
    "acot": (lambda x: mp.pi / 2 - mp.atan(x), [anywhere]),
    "asec": (lambda x: mp.acos(1 / mpf(x)), [outside]),
    "acsc": (lambda x: mp.asin(1 / mpf(x)), [outside]),
    "asind": (lambda x: turned(mp.asin(x) / DEGREE), [unit]),
    "acosd": (lambda x: mp.acos(x) / DEGREE, [unit]),
    "atand": (lambda x: turned(mp.atan(x) / DEGREE), [anywhere]),
    "acotd": (lambda x: 90 - mp.atan(x) / DEGREE, [anywhere]),
    "asecd": (lambda x: mp.acos(1 / mpf(x)) / DEGREE, [outside]),
    "acscd": (lambda x: turned(mp.asin(1 / mpf(x)) / DEGREE), [outside]),
    "to-degrees": (lambda x: mpf(x) / DEGREE, [anywhere]),
    "to-radians": (lambda x: mpf(x) * DEGREE, [anywhere]),
    "exp": (mp.exp, [lambda: R.choice([R.uniform(-700, 700), R.uniform(-3, 3), unit()])]),
    "log": (lambda x: None if x <= 0 else mp.log(x), [anywhere]),
    "log-base": (
        lambda x, b: None if x <= 0 or b <= 0 or b == 1 else mp.log(x) / mp.log(b),
        [anywhere, anywhere],
    ),
    "power": (power, [small, small]),
    "complex-power": (complex_power, [small, small, small, lambda: R.choice([0.0, small()])]),
    "hypot": (lambda x, y: mp.sqrt(mpf(x) ** 2 + mpf(y) ** 2), [anywhere, anywhere]),
    "arg": (
        lambda x, y: None if x == y == 0 else turned(mp.atan2(y, x) / DEGREE),
        [anywhere, anywhere],
    ),
    "polar": (
        lambda r, a: [
            r * zero(mp.cos(mpf(a) * DEGREE)),
            r * zero(mp.sin(mpf(a) * DEGREE)),
        ],
        [anywhere, anywhere],
    ),
}


def number(v):
    if v is None:
        return None
    if isinstance(v, list):
        return [number(x) for x in v]
    return float(v) + 0.0


def main() -> None:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    cases: dict[str, list] = {}
    for name, (f, makers) in FUNCTIONS.items():
        cases[name] = []
        while len(cases[name]) < count:
            args = [make() + 0.0 for make in makers]
            found = number(f(*args))
            if name in ("asind", "atand", "acscd", "arg") and found == 360:
                # The angle just below 360 rounds to 360, which is 0 in the interval of an angle.
                found = 0.0
            cases[name].append([args, found])
    text = ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in cases.items())
    out.write_text("{\n" + text + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
