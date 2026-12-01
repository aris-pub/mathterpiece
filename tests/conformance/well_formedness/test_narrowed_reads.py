"""Conformance tests of the rule narrowed-reads (docs/spec/well-formedness.md)."""

from ._shared import NARROWING, accepted, compile_error, rule

G = "(func g (((int (>= 1) (<= 5)) x)) x) "
K = "((int (>= 0) (<= 5)) k)"


def f(body: str, result: str = "int") -> str:
    return G + f"(func[{result}] f ({K}) {body})"


@rule("narrowed-reads")
class TestNarrowedReads:
    @NARROWING
    def test_a_read_of_n_in_the_branch(self):
        accepted(f("(if (> k 0) (g k) 1)"))

    def test_a_let_name_computed_from_n_outside_the_if_keeps_its_range(self):
        compile_error(f("(let ((m k)) (if (> k 0) (g m) 1))"))

    @NARROWING
    def test_a_let_name_computed_from_n_in_the_branch(self):
        accepted(f("(if (> k 0) (let ((m k)) (g m)) 1)"))

    def test_a_parameter_of_the_same_name_in_the_branch_is_another_binding(self):
        compile_error(f("(if (> k 0) (map {0 1} (fn ((int k)) (g k))) {})", "list[int]"))

    @NARROWING
    def test_an_if_inside_a_branch_starts_from_the_part_set_by_the_outer_if(self):
        inner = "(func h (((int (>= 1) (<= 2)) x)) x) "
        accepted(inner + f("(if (> k 0) (if (< k 3) (h k) 1) 1)"))

    def test_an_if_inside_a_branch_does_not_narrow_past_the_part(self):
        inner = "(func h (((int (>= 2) (<= 2)) x)) x) "
        compile_error(inner + f("(if (> k 0) (if (< k 3) (h k) 1) 1)"))
