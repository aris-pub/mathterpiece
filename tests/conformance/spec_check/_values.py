"""One expression worked out by the compiler and by the page, for the tests of the values.

known(...) declares each input const, so the compiler works out the value. drawn(...) declares the
same inputs free, so the page does. An input is written as its type and its value."""

from fractions import Fraction

from ..live import live


def _worked_out(form: str, expr: str, result: str, before: str, inputs: dict):
    decls = " ".join(f"({type_} {name} {form}{value})" for name, (type_, value) in inputs.items())
    return live(f"{before} {decls} ({result} result {expr})")["result"]


def known(expr: str, result: str, before: str = "", **inputs):
    return _worked_out("const@", expr, result, before, inputs)


def drawn(expr: str, result: str, before: str = "", **inputs):
    return _worked_out("", expr, result, before, inputs)


def both(expr: str, result: str, before: str = "", **inputs) -> tuple:
    """The value that the compiler works out, then the value that the page works out."""
    return known(expr, result, before, **inputs), drawn(expr, result, before, **inputs)


def lit(x) -> str:
    """A number as an mtp literal."""
    return f"{x.numerator}/{x.denominator}" if isinstance(x, Fraction) else repr(x)


def of_type(x) -> str:
    return "int" if isinstance(x, int) else "ratio" if isinstance(x, Fraction) else "real"


def number(x) -> tuple[str, str]:
    """A number as an input."""
    return of_type(x), lit(x)
