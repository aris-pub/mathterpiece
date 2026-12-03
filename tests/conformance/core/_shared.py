"""What the conformance tests of docs/spec/core.md share: imports, sources and helpers."""

import itertools

import pytest

from ..support import (
    accepted,
    compile_error,
    in_folder,
    mtpc,
    obj,
    rejected,
    same_meaning,
    value,
)


def typ(src, name):
    attribute = accepted(src).get(name).value
    return attribute.expr.type if attribute.bound else attribute.type


rule = pytest.mark.rule


SCENE = "(scene s (circle p (r 1)) (group g (circle q (r 2))))\n"

RAND = "(import rand rand rand-int next-seed) "

FREE = "(bool a true) (bool b true) (bool c false)\n"

__all__ = [
    "itertools",
    "pytest",
    "accepted",
    "compile_error",
    "in_folder",
    "mtpc",
    "obj",
    "rejected",
    "same_meaning",
    "value",
    "typ",
    "rule",
    "SCENE",
    "RAND",
    "FREE",
]
