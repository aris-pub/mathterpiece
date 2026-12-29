"""The text of a real or of a complex by a format spec (docs/spec/builtins.md, rule
string-functions). It is the text that Python 3.12 gives, except for the rounding: a real is rounded
by the shortest decimal that converts back to it, with halves away from 0 (docs/spec/evaluation.md,
rule rounding).
web/src/format.ts does the same on the page."""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

SPEC = re.compile(
    r"(?:(?P<fill>.)?(?P<align>[<>=^]))?(?P<sign>[-+ ])?(?P<z>z)?(?P<alt>#)?(?P<zero>0)?"
    r"(?P<width>\d+)?(?P<group>[,_])?(?:\.(?P<precision>\d+))?(?P<type>[eEfFgGn%])?",
    re.S,
)
WHOLE = re.compile(r"\d+")


def takes_precision(spec: str) -> bool:
    """Whether a format spec with no type of an int has a precision."""
    m = SPEC.fullmatch(spec)
    return m is not None and m["precision"] is not None


def format_real(d: Decimal, spec: str) -> str:
    """The text of a decimal by a format spec with a type of a real, or with a precision."""
    m = _parts(spec)
    sign, body = _number(d, m, m["sign"] or "", not m["type"])
    return _padded(sign, body, m, ">")


def format_complex(re_: Decimal, im: Decimal, spec: str) -> str:
    """The text of a complex: its two parts, each as a real, and j. With no type, a real part of 0
    is left out, and two parts are in parentheses, as Python's str writes them."""
    m = _parts(spec)
    if m["type"] == "%" or m["align"] == "=" or m["zero"] and not m["fill"]:
        raise ValueError(f"no format spec of a complex: {spec!r}")
    plain = not m["type"]
    alone = plain and not re_
    lead = "" if alone else "".join(_number(re_, m, m["sign"] or "", False))
    text = lead + "".join(_number(im, m, (m["sign"] or "") if alone else "+", False)) + "j"
    return _padded("", f"({text})" if plain and not alone else text, m, ">")


def _parts(spec: str) -> re.Match:
    m = SPEC.fullmatch(spec)
    if m is None:
        raise ValueError(f"no format spec of a real: {spec!r}")
    return m


def _number(d: Decimal, m: re.Match, plus: str, point: bool) -> tuple[str, str]:
    """The sign of a number, with plus for one that is not below 0, and its digits. With point, a
    number with no type keeps a digit after the point."""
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
        elif not kind and m["precision"] is None:
            # The part of a complex with neither a type nor a precision: every digit.
            body = repr(float(size)).removesuffix(".0")
        else:
            body = _general(size, max(places, 1), bool(m["alt"]), point)
    if m["alt"] and kind in ("f", "F", "e", "E", "%") and "." not in body:
        whole = WHOLE.match(body)[0]
        body = f"{whole}.{body[len(whole) :]}"
    body = body.upper() if kind in ("E", "G") else body
    shown = re.sub(r"[eE].*", "", body)
    hidden = bool(m["z"]) and not re.search("[1-9]", shown)
    sign = "-" if d.is_signed() and not hidden else plus.strip("-")
    if m["group"]:
        whole = WHOLE.match(body)[0]
        body = _grouped(whole, m, len(sign) + len(body) - len(whole)) + body[len(whole) :]
    return sign, body


def _grouped(whole: str, m: re.Match, others: int) -> str:
    """The digits before the point in groups of three. The 0s that pad a number are grouped too, as
    many as fill the width beside the others characters of the text."""
    zeros = m["zero"] and not m["align"] or m["fill"] == "0" and m["align"] == "="
    while True:
        digits = re.sub(r"(?<=\d)(?=(\d{3})+$)", m["group"], whole)
        if not zeros or len(digits) + others >= int(m["width"] or 0):
            return digits
        whole = "0" + whole


def _padded(sign: str, body: str, m: re.Match, usual: str) -> str:
    fill = m["fill"] or ("0" if m["zero"] else " ")
    align = m["align"] or ("=" if m["zero"] else usual)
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
