"""What the conformance tests of docs/spec/evaluation.md share: imports, sources and helpers."""

import math
from fractions import Fraction

import pytest

from ..support import accepted, compile_error, in_folder, is_bound, mtpc, obj, same_meaning, value

RAND = "(import rand rand rand-int next-seed) "

# The binary64 number nearest to 10^150, to which a real is clamped.
REAL_LIMIT = 1e150


def clamped(exact: Fraction) -> float:
    """An exact value rounded to the nearest binary64 number, then clamped to the number limit."""
    try:
        x = float(exact)
    except OverflowError:
        x = math.inf if exact > 0 else -math.inf
    return max(-REAL_LIMIT, min(REAL_LIMIT, x))


rule = pytest.mark.rule


# f gives none at 0, and its body is proved once, for every real x.
INVERSE = "(func f ((real x)) (/ 1 x))\n"

GIVES_NONE = [
    ("(/ 1 x)", "real", "0"),
    ("(mod 1 x)", "real", "0"),
    ("(^ x -1)", "real", "0"),
    ("(^ x 0.5)", "real", "-2"),
    ("(sqrt x)", "real", "-1"),
    ("(log x)", "real", "0"),
    ("(log x 2)", "real", "-1"),
    ("(log 2 x)", "real", "1"),
    ("(log 2 x)", "real", "0"),
    ("(tand x)", "real", "90"),
    ("(tand x)", "real", "-270"),
    ("(secd x)", "real", "90"),
    ("(cscd x)", "real", "180"),
    ("(cotd x)", "real", "0"),
    ("(csc x)", "real", "0"),
    ("(cot x)", "real", "0"),
    ("(asin x)", "real", "1.5"),
    ("(acos x)", "real", "-2"),
    ("(asind x)", "real", "2"),
    ("(acosd x)", "real", "2"),
    ("(asec x)", "real", "0.5"),
    ("(acsc x)", "real", "0"),
    ("(asecd x)", "real", "-0.5"),
    ("(acscd x)", "real", "0.9"),
    ("(let ((p [x 0])) p.arg)", "real", "0"),
    ("(range 0 1 (gap x))", "real", "0"),
    ("(range 0 1 (num x))", "int", "-1"),
]

GIVES_NONE_FOLD_REJECTS = [
    ("(min x)", "list[real]", "(as list[real] {})"),
    ("(max x)", "list[real]", "(as list[real] {})"),
    ("(range 0 x (gap 1))", "int", "2000000"),
    ("(. {1 2 3} x)", "int", "3"),
    ("(. {1 2 3} x)", "int", "-4"),
]


def _sites(d: dict) -> dict:
    """The site of each random variable of a .mtpc, by name."""
    found = {}
    for o in d["objects"]:
        bound = o.get("value", {}).get("bound")
        if bound and bound[0] in ("rand", "rand-int", "pick", "shuffle"):
            found[o["name"]] = bound[2]
    return found


__all__ = [
    "Fraction",
    "pytest",
    "accepted",
    "compile_error",
    "in_folder",
    "is_bound",
    "mtpc",
    "obj",
    "same_meaning",
    "value",
    "RAND",
    "REAL_LIMIT",
    "clamped",
    "rule",
    "INVERSE",
    "GIVES_NONE",
    "GIVES_NONE_FOLD_REJECTS",
    "_sites",
]
