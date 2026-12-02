"""Tests of the rules on writers and on what reads what in the new prove step
(mathterpiece/middle/writers.py)."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.resolve import resolve
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.middle.writers import check
from mathterpiece.parse import parse

SCENE = "(scene s (circle c (r 1)))"


def ok(src: str) -> None:
    check(resolve(rewrite(parse(src))))


def error(src: str) -> None:
    with pytest.raises(CompileError):
        ok(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (real m (* 2 k)) (slider s m (from 0) (to 1))",
        "(real k 1 (const)) (button b (move k (to 2)))",
        "(real k 1) (real m (* 2 k)) (button b (move m (to 2)))",
        "(real k 1) (scene s (circle c (r k))) (button b (move c.r (to 2)))",
        "(real k 1) (scene s (circle c (x k))) (button b (move c.pos (to [1 1])))",
        "(list[real] xs {1 2}) (int i 0) (button b (move xs[i] (to 3)))",
        "(func f ((real x)) x) (button b (move f (to 1)))",
    ],
)
def test_a_target_that_is_not_free_is_a_compile_error(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (slider s k (from 0) (to 1))",
        "(real k 1) (real m free@(* 2 k)) (button b (move m (to 2)))",
        SCENE + " (button b (move c.r (to 2)))",
        SCENE + " (button b (move c.pos (to [1 1])))",
        "(list[real] xs {1 2}) (button b (move xs[0] (to 3)))",
        "(real k 1) (scene s (circle c (r k))) (canvas v s (on-show c (in-order"
        " (move c.drawn (to 1)) (move c.opacity (to 1)) (move c.r (to 0)))))",
    ],
)
def test_a_free_target(src):
    ok(src)


@pytest.mark.parametrize(
    "src",
    [
        SCENE + " (real k 1) (canvas v s (on-drag c (move k (to 1)) (< 1 k)))",
        SCENE + " (real k 1) (real j 1) (canvas v s (on-drag c (move k (to 1)) (< j 2)))",
        SCENE + " (real k 1) (canvas v s (on-drag c (move k (to 1)) (< k (* 2 k))))",
        SCENE + " (real k 1) (real m (+ k 1)) (canvas v s (on-drag c (move k (to 1)) (< k m)))",
    ],
)
def test_a_guard_that_breaks_the_rule_is_a_compile_error(src):
    error(src)


def test_a_guard_on_the_x_of_a_moved_pos():
    ok(SCENE + " (canvas v s (on-drag c (as p) (move c.pos (to p)) (<= c.x 5) (>= c.y 0)))")


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (button b (at-once (move k (to 1)) (move k (to 2))))",
        "(real k 1) (button b (with-lag (lag 0.5) (move k (to 1) (duration 2))"
        " (move k (to 2) (duration 2))))",
        SCENE + " (button b (at-once (move c.pos (to [1 1])) (move c.x (to 2))))",
    ],
)
def test_two_members_that_write_one_container_at_once(src):
    error(src)


@pytest.mark.parametrize(
    "src",
    [
        "(real k 1) (button b (in-order (move k (to 1) (duration 1)) (move k (to 2))))",
        "(real k 1) (real j 1) (button b (at-once (move k (to 1)) (move j (to 2))))",
    ],
)
def test_members_that_do_not_overlap(src):
    ok(src)


def test_an_attribute_that_reads_itself_through_another():
    error("(scene s (circle c (r c.stroke-width) (stroke-width c.r)))")


def test_an_exists_when_that_reads_its_own_shape():
    error("(real k 1) (scene s (circle|none a (r k)) (exists-when a (> (or? a.r 0) 1)))")
