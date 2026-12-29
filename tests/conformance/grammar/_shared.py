"""What the conformance tests of docs/spec/grammar.md share: imports, sources and helpers."""

import pytest
from helpers import field, interp

from mathterpiece.nodes import (
    Amp,
    Bar,
    Brackets,
    ComplexLit,
    IntLit,
    ListLit,
    NoneLit,
    PointLit,
    RatioLit,
    RealLit,
    StrLit,
)

from ..support import (
    REJECTION,
    accepted,
    compile_error,
    form,
    forms,
    in_folder,
    items,
    mtpc,
    name,
    obj,
    rejected,
    same_meaning,
    syntax_error,
    value,
)

rule = pytest.mark.rule


ANIMATION = "(move k (to 1) (duration 1))"


D = name(".")


def dot(x, y):
    return form(D, x, y)


__all__ = [
    "pytest",
    "same_meaning",
    "field",
    "interp",
    "Amp",
    "Bar",
    "Brackets",
    "ComplexLit",
    "IntLit",
    "ListLit",
    "NoneLit",
    "PointLit",
    "RatioLit",
    "RealLit",
    "StrLit",
    "REJECTION",
    "accepted",
    "compile_error",
    "form",
    "forms",
    "in_folder",
    "items",
    "mtpc",
    "name",
    "obj",
    "rejected",
    "syntax_error",
    "value",
    "rule",
    "ANIMATION",
    "D",
    "dot",
]
