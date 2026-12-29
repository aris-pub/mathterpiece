"""Tests of docs/spec/scope.md, written from the spec alone."""

import pytest

from ..live import live
from ..support import compile_error, in_folder

rule = pytest.mark.rule


@rule("name-lookup", "scopes")
class TestWhichDeclarationANameRefersTo:
    @pytest.mark.parametrize(
        "src, name, held",
        [
            ("(real a 1) (let ((a (+ a 1))) (real c a))", "c", 2),
            ("(let ((a 1)) (real a 2) (real b a))", "b", 1),
            ("(real a 3) (let ((b (* 2 a)) (a 10)) (real c (+ a b)))", "c", 16),
            ("(real x 7) (func f ((real y)) (+ x y)) (let ((x 100)) (real a (f 1)))", "a", 8),
            ("(real a 1) (record r (real a 5) (real b a)) (real c a)", "r.b", 5),
            ("(int n const@3) (foreach n (range 0 n) (real @'v-{n}' n))", "v-2", 2),
            ("(real a pi) (real pi 3) (real b (- a pi))", "b", 0.14159265358979312),
            (
                "(real k 1) (motif m ((real k 2)) (circle c (r (abs k)))) (scene s (m a))",
                "a.c.r",
                2,
            ),
        ],
    )
    def test_the_innermost_one_before_the_use(self, src, name, held):
        assert live(src)[name] == held

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach i 2 (real @'a-{i}' i)) (real c i)",
            "(let ((a b) (b 1)) (real c a))",
            "(func f () (g)) (func g () 1)",
            "(record r (real q 1)) (real c q)",
            "(func f ((real p)) p) (real c p)",
        ],
    )
    def test_a_name_outside_its_scope(self, src):
        compile_error(src)


@rule("one-declaration-per-scope")
class TestOneDeclarationPerScope:
    @pytest.mark.parametrize(
        "src",
        [
            "(real a-1 5) (foreach i 2 (real @'a-{i}' i))",
            "(foreach i 2 (real @'a-{i}' i)) (real a-1 5)",
            "(foreach i 2 (real @'a-{(* 0 i)}' i))",
            "(import colors) (real colors 1)",
            "(motif m ((real t 1)) (as t) (circle c))",
            "(scene s (group g (circle a)) (group h (circle a)))",
        ],
    )
    def test_a_second_one_is_refused(self, src):
        compile_error(src)


@rule("motif-names-hide-nothing")
class TestMotifNames:
    def test_a_name_of_a_file_that_is_imported_whole(self, tmp_path):
        lib = {"lib.mtp": "(real ink const@1)"}
        in_folder(tmp_path, lib, "(import lib) (motif m () (circle ink)) (scene s (m a))")

    def test_a_name_declared_after_the_motif(self):
        src = "(motif m () (circle k (r 3))) (real k 1) (scene s (m a)) (real b k)"
        assert live(src).values("a.k.r", "b") == [3, 1]

    def test_a_built_name_of_a_shape(self):
        compile_error("(real k-1 1) (motif m () (foreach i 2 (circle @'k-{i}'))) (scene s (m a))")
