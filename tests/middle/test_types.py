"""Tests of the types of the new prove step (mathterpiece/middle/types.py), by Rule subtypes."""

from fractions import Fraction

import pytest

from mathterpiece.middle.types import (
    ANGLE,
    BOOL,
    COMPLEX,
    INT,
    NONE,
    NONNEG,
    RATIO,
    REAL,
    UNIT,
    UNKNOWN,
    FuncT,
    ListT,
    Obj,
    Refined,
    subtype,
    union,
)


@pytest.mark.parametrize(
    "a, b",
    [
        (INT, RATIO),
        (RATIO, REAL),
        (INT, COMPLEX),
        (UNIT, REAL),
        (UNIT, NONNEG),
        (REAL, union(REAL, NONE)),
        (ListT(INT), ListT(REAL)),
        (ListT(INT, 3), ListT(INT)),
        (FuncT((REAL,), REAL), FuncT((UNIT,), REAL)),
        (Refined(REAL, Fraction(0)), Refined(REAL, Fraction(-1))),
        (Refined(INT, Fraction(1)), Refined(INT, Fraction(1))),
        (Obj("circle"), Obj("shape")),
        (Obj("motif", 7), Obj("shape")),
        (Obj("font"), Obj("record")),
        (Obj("slider"), Obj("writer")),
        (UNKNOWN, INT),
        (INT, UNKNOWN),
    ],
)
def test_subtypes(a, b):
    assert subtype(a, b)


@pytest.mark.parametrize(
    "a, b",
    [
        (REAL, INT),
        (union(REAL, NONE), REAL),
        (ListT(INT), ListT(INT, 3)),
        (FuncT((UNIT,), REAL), FuncT((REAL,), REAL)),
        (NONNEG, UNIT),
        (ANGLE, REAL),
        (REAL, ANGLE),
        (Obj("shape"), Obj("circle")),
        (Obj("motif", 7), Obj("motif", 8)),
        (BOOL, INT),
    ],
)
def test_not_subtypes(a, b):
    assert not subtype(a, b)


def test_a_union_leaves_out_a_type_that_another_holds():
    assert union(INT, REAL) == REAL
    assert union(REAL, NONE, INT) == union(REAL, NONE)
