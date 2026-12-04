"""Tests of the types that the new prove step gives (mathterpiece/middle/prove.py), by
docs/spec/types.md and the signatures of docs/spec/builtins.md."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.prove import _strip, prove
from mathterpiece.middle.resolve import resolve
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.middle.types import (
    BOOL,
    COMPLEX,
    INT,
    NONE,
    POINT,
    RATIO,
    REAL,
    STRING,
    ListT,
    union,
)
from mathterpiece.parse import parse


def types(src: str) -> dict:
    r = resolve(rewrite(parse(src)))
    t = prove(r)
    return {d.text: t[k] for k, d in r.decls.items() if k in t}


def type_of(expr: str, decls: str = "") -> object:
    """The type of an expression, read through a let so that no declared type hides it."""
    return types(
        f"{decls} (real|int|ratio|complex|bool|string|point|none dummy 0)"
        f" (func f () (let ((probe {expr})) probe))"
    )["probe"]


def error(src: str) -> None:
    with pytest.raises(CompileError):
        prove(resolve(rewrite(parse(src))))


@pytest.mark.parametrize(
    "expr, t",
    [
        ("(+ 1 (if true 2 3.5))", INT),
        ("(if (< pi 3) 1 2.5)", REAL),
        ("1", INT),
        ("1/2", RATIO),
        ("1.5", REAL),
        ("1+2i", COMPLEX),
        ("'a'", STRING),
        ("true", BOOL),
        ("(+ 1 2)", INT),
        ("(+ 1 2.5)", REAL),
        ("(/ 1 2)", RATIO),
        ("(* 2 1+1i)", COMPLEX),
        ("(< 1 2)", BOOL),
        ("(point-of 1 2)", POINT),
        ("(list-of 1 2)", ListT(INT)),
        ("(if true 1 2.5)", INT),
        ("(sqrt 2)", REAL),
        ("(abs 2)", INT),
        ("(abs 3+4i)", REAL),
        ("(sum (list-of 1 2))", INT),
        ("(first (list-of 1 2) (fn ((int x)) (> x 1)))", union(INT, NONE)),
        ("(map (list-of 1 2) (fn ((int x)) (* 2.5 x)))", ListT(REAL)),
        ("(somes (list-of 1 none))", ListT(INT)),
    ],
)
def test_the_type_of_an_expression(expr, t):
    assert _strip(type_of(expr)) == t


def test_a_declared_function_has_its_parameter_and_result_types():
    f = types("(func f ((real x)) (* 2 x))")["f"]
    assert (f.params, _strip(f.result)) == ((REAL,), REAL)


@pytest.mark.parametrize(
    "src",
    [
        "(real v 'a')",
        "(int v 2.5)",
        "(real v (if 1 2 3))",
        "(real v (sqrt 'a'))",
        "(real v (+ 1 'a'))",
        "(bool v (not 1))",
        "(real v (< 'a' 1))",
        "(list[int] v (joined (list-of 1) (list-of 'a')))",
        "(func[int] f ((int x)) (/ x 2))",
        "(func f ((real x)) x) (real v (f 'a'))",
        "(func f ((real x)) x) (real v (f 1 2))",
    ],
)
def test_a_type_that_is_not_the_expected_one_is_a_compile_error(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real v 1)",
        "(real v 1/2)",
        "(complex v 2)",
        "(list[real] v (list-of 1 2))",
        "(real|none v none)",
        "(func[real] f ((int x)) x)",
        "(real v (max 1 2.5))",
    ],
)
def test_a_subtype_is_accepted(src):
    prove(resolve(rewrite(parse(src))))


@pytest.mark.parametrize(
    "src",
    [
        "(scene s (circle c (r 'a')))",
        "(scene s (circle c (fill 2)))",
        "(scene s (text t 3))",
        "(scene s (circle c (r 1))) (string v c.r)",
        "(record st (real w 1)) (string v st.w)",
        "(record st (real w 1)) (real v st.h)",
        "(point p [1 2]) (string v p.x)",
        "(real k 1) (scene s (circle c (r 1))) (canvas v s (on-click c (move k (to 'a'))))",
        "(list[real] xs {1 2}) (string v xs.length)",
    ],
)
def test_the_arguments_of_declarations_and_the_parts_of_values_are_typed(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(scene s (circle c (r 2) (fill #'ff0000')))",
        "(scene s (circle c (r 1))) (real v c.r)",
        "(scene s (circle|none c (r 1))) (real|none v c.r)",
        "(record st (real w 1)) (real v st.w)",
        "(point p [1 2]) (real v p.x)",
        "(real k 1) (scene s (circle c (r 1))) (canvas v s (on-click c (move k (to 2))))",
    ],
)
def test_well_typed_arguments_and_parts(src):
    prove(resolve(rewrite(parse(src))))


def test_an_if_whose_test_is_not_known_has_the_broader_type_of_its_branches():
    assert _strip(type_of("(if c 1 2.5)", "(bool c true)")) == REAL


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1 (>= 0) (<= 2)) (real v (* 2 k) (<= 4))",
        "(real k 1 (>= 1)) (real v (/ 1 k) (<= 1))",
        "(scene s (foreach i 3 (circle_ (r i))))",
        "(real k const@2) (real v k (>= 0))",
        "(func[(real (>= 0) (<= 5))] f ((real x)) (min 5 (abs x)))",
        "(real v (if true 1 (/ 1 0)))",
        "(real v (sqrt 4) (>= 0))",
    ],
)
def test_conditions_that_the_ranges_prove(src):
    prove(resolve(rewrite(parse(src))))


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1 (>= 0) (<= 2)) (real v (* 3 k) (<= 4))",
        "(real k 1) (scene s (circle c (r k)))",
        "(real k 1 (>= -1)) (func f (((real (>= 0)) x)) x) (real v (f k))",
        "(int v 5 (<= 3))",
        "(func[(real (>= 0))] f ((real x)) x)",
    ],
)
def test_conditions_that_the_ranges_do_not_prove_are_compile_errors(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (real v (/ 1 k))",
        "(real k 1) (real v (sqrt k))",
        "(real k 1 (>= -2) (<= 2)) (real v (asin k))",
        "(list[real] xs {1 2}) (int i 0) (real v xs[i])",
        "(real v (sqrt -1))",
        "(real k 1) (real v (if (= k 0) 0 (/ 1 k)))",
        "(real k 1) (bool v (if (/ 1 k) true false))",
    ],
)
def test_a_value_that_may_be_none_goes_only_where_none_is_allowed(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (real|none v (/ 1 k))",
        "(real k 1 (>= 1)) (real v (/ 1 k))",
        "(real k 1) (real|none v (+ 1 (/ 1 k)))",
        "(list[real] xs const@{1 2}) (int i 0 (>= 0) (<= 1)) (real v xs[i])",
        "(real v (min 1 2))",
        "(real v (csc (/ pi 2)))",
        "(real k 1 (>= 0)) (real v (if (= k 0) 0 (/ 1 k)))",
        "(int n 1) (real v (if (> n 0) (sqrt n) 0))",
        "(real k 1) (scene s (circle|none c (r (/ 1 k))))",
    ],
)
def test_none_where_it_is_allowed_or_proved_away(src):
    prove(resolve(rewrite(parse(src))))


def test_a_value_that_may_break_a_condition_and_has_no_range():
    """The message is "N may break C" (docs/spec/errors.md, Rule unproved-conditions), with no
    range when the value has none, such as a list."""
    with pytest.raises(CompileError, match="may break") as e:
        prove(resolve(rewrite(parse("(real k 1) (list[(real (>= 0))] v {k 2})"))))
    assert "None" not in str(e.value)
