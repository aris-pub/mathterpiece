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
