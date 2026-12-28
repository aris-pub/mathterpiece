"""The text of a real by a format spec (docs/spec/builtins.md, rule string-functions). It is the
text that Python 3.12 gives, except for the rounding: a real is rounded by the shortest decimal
that converts back to it, with halves away from 0 (docs/spec/evaluation.md, rule rounding).
web/src/format.ts does the same on the page."""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

SPEC = re.compile(
    r"(?:(?P<fill>.)?(?P<align>[<>=^]))?(?P<sign>[-+ ])?(?P<z>z)?(?P<alt>#)?(?P<zero>0)?"
    r"(?P<width>\d+)?(?P<group>[,_])?(?:\.(?P<precision>\d+))?(?P<type>[eEfFgG%])?",
    re.S,
)


def format_real(d: Decimal, spec: str) -> str:
    """The text of a decimal by a format spec with a type of a real, or with a precision."""
    m = SPEC.fullmatch(spec)
    if m is None:
        raise ValueError(f"no format spec of a real: {spec!r}")
    kind = m["type"] or ""
    places = int(m["precision"]) if m["precision"] is not None else 6
    size = abs(d)
    with localcontext() as exact:
        exact.prec = 1000 + places
        if kind in ("f", "F"):
            body = _fixed(size, places)
        elif kind == "%":
            body = _fixed(size * 100, places) + "%"
        elif kind in ("e", "E"):
            body = _scientific(size, places)
        else:
            body = _general(size, max(places, 1), bool(m["alt"]), not kind)
    if m["alt"] and kind in ("f", "F") and "." not in body:
        body += "."
    body = body.upper() if kind in ("E", "G") else body
    if m["group"]:
        whole, dot, rest = body.partition(".")
        if whole.isdigit():
            body = f"{int(whole):{m['group']}}{dot}{rest}"
    shown = re.sub(r"[eE].*", "", body)
    hidden = bool(m["z"]) and not re.search("[1-9]", shown)
    sign = "-" if d.is_signed() and not hidden else (m["sign"] or "").strip("-")
    fill, align = m["fill"] or " ", m["align"]
    if m["zero"] and not align:
        fill, align = "0", "="
    room = max(int(m["width"] or 0) - len(sign) - len(body), 0)
    if align == "=":
        return sign + fill * room + body
    if align == "<":
        return sign + body + fill * room
    if align == "^":
        return fill * (room // 2) + sign + body + fill * (room - room // 2)
    return fill * room + sign + body


def _rounded(x: Decimal, exponent: int) -> Decimal:
    """x rounded to a multiple of a power of 10, halves away from 0."""
    return x.quantize(Decimal(1).scaleb(exponent), rounding=ROUND_HALF_UP)


def _fixed(x: Decimal, places: int) -> str:
    return f"{_rounded(x, -places):f}"


def _digits(x: Decimal, n: int) -> tuple[str, int]:
    """The first n digits of x once rounded to them, and the power of 10 of the first."""
    if not x:
        return "0" * n, 0
    first = _rounded(x, x.adjusted() - n + 1).adjusted()
    kept = _rounded(x, first - n + 1)
    return "".join(map(str, kept.as_tuple().digits)).ljust(n, "0")[:n], first


def _scientific(x: Decimal, places: int) -> str:
    digits, first = _digits(x, places + 1)
    head = digits[0] + ("." + digits[1:] if places else "")
    return f"{head}e{'-' if first < 0 else '+'}{abs(first):02d}"


def _general(x: Decimal, n: int, alternate: bool, point: bool) -> str:
    """The g of Python, and with point, its format with a precision and no type, which goes to an
    exponent one digit sooner and keeps a digit after the point."""
    _, first = _digits(x, n)
    fits = -4 <= first < (n - 1 if point else n)
    text = _fixed(x, max(n - 1 - first, 0)) if fits else _scientific(x, n - 1)
    head, e, power = text.partition("e")
    if not alternate and "." in head:
        head = head.rstrip("0").rstrip(".")
    if alternate and "." not in head:
        head += "."
    if fits and point and not head.rpartition(".")[1]:
        head += ".0"
    elif fits and point and head.endswith("."):
        head += "0"
    return head + e + power
