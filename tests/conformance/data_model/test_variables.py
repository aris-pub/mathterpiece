"""Conformance tests of the rule variables (docs/spec/data-model.md)."""

from mathterpiece.errors import CompileError

from ._shared import accepted, compile_error, pytest, rule


@rule("variables")
class TestVariables:
    def test_a_bound_variable_follows_its_expression(self):
        m = accepted("(real a 1) (real b (* 2 a))")
        assert m.get("b").value.bound

    def test_a_variable_with_no_name_is_an_error(self):
        compile_error("(real_ 1)")

    @pytest.mark.parametrize(
        "src",
        [
            "(real a (* 2 pi))",
            "(real c const@3) (real a (* 2 c))",
            "(real c const@3) (real b (* 2 c)) (real a (+ b 1))",
            "(func twice ((real x)) (* 2 x)) (real c const@3) (real a (twice c))",
        ],
    )
    def test_a_known_expression_that_reads_only_const_containers_is_const(self, src):
        accepted(src)
        rejected(src + " (slider s a (from 0) (to 9))", "const")

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 3)",
            "(real a (* 2 3))",
            "(real c const@3) (real a free@(* 2 c))",
        ],
    )
    def test_a_variable_that_reads_no_container_or_is_free_may_be_written_to(self, src):
        accepted(src + " (slider s a (from 0) (to 9))")

    @pytest.mark.parametrize(
        "src",
        [
            "(real k 1) (real c const@k) (real a (+ c 1))",
            "(real k 1) (real c const@k) (real b (* 2 c)) (real a (+ b 1))",
            "(real k 1) (real c const@k) (func f ((real x)) (* 2 x)) (real a (f c))",
            "(import rand rand) (rand-seed sd 1) (real c const@(rand 0 1)) (real a (+ c 1))",
            "(scene s (circle c (x 1) (r 2))) (real k const@c.r) (real a (+ k pi))",
            "((real (>= 0)) k 1) (scene s (circle c (r const@k))) (real a (+ c.r 1))",
            "((real (>= 0)) k 1) (variant dot () (circle_ (r const@k))) (scene s (dot d))"
            " (real a (+ d.r 1))",
            "(real k 1) (motif m () (real w const@k) (circle c (r 1))) (scene s (m d))"
            " (real a (+ d.w 1))",
        ],
    )
    def test_a_variable_that_reads_a_const_one_that_is_not_known_is_bound(self, src):
        assert accepted(src).get("a").value.bound
        rejected(src + " (slider sl a (from 0) (to 9))", "bound")

    def test_a_const_variable_that_is_not_known_rejects_every_write(self):
        rejected("(real k 1) (real a const@k) (slider sl a (from 0) (to 9))", "const")

    def test_an_attribute_that_reads_such_a_variable_through_a_let_is_bound(self):
        src = "((real (>= 0)) k 1) (real c const@k) (scene s (let ((j c)) (circle d (r j))))"
        rejected(src + " (button b (move d.r (to 2) (duration 0)))", "bound")

    @pytest.mark.parametrize(
        "src",
        [
            "(real c const@3) (real k 1) (real a (* k c))",
            "(real k 1) (func g ((real x)) (* k x)) (real c const@3) (real a (g c))",
        ],
    )
    def test_a_variable_that_also_reads_a_free_one_is_bound(self, src):
        rejected(src + " (slider s a (from 0) (to 9))", "bound")


def rejected(src: str, status: str) -> None:
    with pytest.raises(CompileError) as e:
        accepted(src)
    assert f"is {status}" in e.value.msg
