"""Tests of docs/spec/binding-time.md, written from the spec alone."""

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


def after(src: str, movement: str):
    """The page of a source after one press of a button with the movement."""
    page = live(f"{src} (button press {movement})")
    page.press("press")
    return page


@rule("known-when-compiling")
class TestKnownWhenCompiling:
    @pytest.mark.parametrize(
        "src, name, held",
        [
            (
                "(int a const@2) (int b (* 2 a)) (int c (+ b 1)) (foreach i c (real @'v-{i}' i))",
                "v-4",
                4,
            ),
            ("(record r (int n const@2)) (foreach i r.n (real @'v-{i}' i))", "v-1", 1),
            ("(record r (record q (int n const@2))) (real c (/ 1 r.q.n))", "c", 0.5),
            ("(scene s (circle b (r const@2))) (real c (/ 1 b.r))", "c", 0.5),
            (
                "(motif m ((int n const@2)) (circle c)) (scene s (m a (n 3)))"
                " (foreach i a.n (real @'v-{i}' i))",
                "v-2",
                2,
            ),
        ],
    )
    def test_a_const_container(self, src, name, held):
        assert live(src)[name] == held

    @pytest.mark.parametrize(
        "src",
        [
            "(int a 2) (foreach i a (real @'v-{i}' i))",
            "(int a const@2) (int b free@a) (foreach i b (real @'v-{i}' i))",
        ],
    )
    def test_a_free_container_is_not_known(self, src):
        compile_error(src)


@rule("free-starting-value", "const-value")
class TestValuesWhenThePageOpens:
    def test_the_attributes_of_a_shape(self):
        src = "(nonneg k 3) (scene s (circle c (r const@k) (x free@(* 2 k)) (stroke-width k)))"
        page = after(src, "(jump k 5)")
        assert page.values("c.r", "c.x", "c.stroke-width") == [3, 6, 5]

    def test_the_parameters_of_a_motif(self):
        src = (
            "(real k 2) (motif m ((real p 0) (real q 0) (real w 0)) (circle c))"
            " (scene s (m a (p k) (q const@k) (w free@k)))"
        )
        assert after(src, "(jump k 5)").values("a.p", "a.q", "a.w") == [5, 2, 2]
        assert after(src, "(jump a.w 7)")["a.w"] == 7
        compile_error(src + "(button b (jump a.q 1))")
        compile_error(src + "(button b (jump a.p 1))")


@rule("what-reads-what")
class TestReadsOfThePage:
    PAGE = """(real k 0) (scene s (circle c)) (canvas v (x 1) (y 2) (width 3) (height 4) s)
        (slider sz k (from 0) (to 9) (label 'w')) """

    @pytest.mark.parametrize(
        "src",
        [
            "(string q sz.label)",
            "(string q sz.name)",
            "(func f () v.x)",
            "(let ((q v.x)) (real a q))",
            "(record r (real a v.x))",
            "(motif m () (circle d (r (abs v.x))))",
            "(variant q ((real a 1)) (circle_ (y a) (x v.x)))",
            "(animation m () (move k (to v.x)))",
        ],
    )
    def test_a_read_outside_a_view_and_a_writer(self, src):
        compile_error(self.PAGE + src)

    def test_a_writer_reads_a_view(self):
        page = live(self.PAGE + "(foreach i 2 (button @'b-{i}' (jump k (+ v.x i))))")
        page.press("b-1")
        assert page["k"] == 2

    @pytest.mark.parametrize(
        "src", ["(var q canvas v)", "(list[control] q {sz})", "(bool q (= v v))"]
    )
    @fault(23, "a variable at the top level may read a view or a control itself")
    def test_a_view_or_a_control_itself(self, src):
        compile_error(self.PAGE + src)
