"""Conformance tests of the rule no-dependency-cycles (docs/spec/well-formedness.md)."""

from ._shared import (
    AS_NAME,
    OWN_ATTRIBUTES,
    accepted,
    compile_error,
    examples,
    given,
    rejected,
    rule,
    st,
    value,
)

# Attributes of a circle that may each hold the absolute value of another.
ATTRIBUTES = ["x", "y", "r", "stroke-width"]

ORDERS = st.permutations(ATTRIBUTES).flatmap(lambda p: st.integers(1, len(p)).map(lambda n: p[:n]))


def circle(reads: dict[str, str]) -> str:
    """A circle c whose attribute a reads the attribute reads[a] of c, or is 1."""
    items = " ".join(f"({a} {f'(abs c.{b})' if b else 1})" for a, b in reads.items())
    return f"(scene s (circle c {items}))"


@rule("no-dependency-cycles")
class TestNoDependencyCycles:
    def test_a_variable_that_reads_itself(self):
        compile_error("(real k (+ k 1))")

    @examples(20)
    @given(st.integers(1, 12))
    def test_a_chain_of_bound_variables(self, n):
        chain = " ".join(f"(real a{i} (+ a{i - 1} 1))" for i in range(1, n + 1))
        assert value(f"(real a0 1 (const)) {chain}", f"a{n}") == n + 1

    def test_a_cycle_through_two_shapes(self):
        rejected("(scene s (circle a (r b.r)) (circle b (r a.r)))")

    @examples(30)
    @given(ORDERS)
    def test_a_cycle_through_attributes_of_one_shape(self, order):
        compile_error(circle({a: order[(i + 1) % len(order)] for i, a in enumerate(order)}))

    @OWN_ATTRIBUTES
    @examples(30)
    @given(ORDERS)
    def test_a_chain_through_attributes_of_one_shape(self, order):
        reads = {a: order[i + 1] for i, a in enumerate(order[:-1])}
        accepted(circle(reads | {order[-1]: None}))

    def test_a_shape_that_reads_its_own_attribute_through_its_group(self):
        compile_error("(scene s (group g (circle a (r g[0].r))))")

    def test_a_function_that_calls_itself_makes_no_cycle(self):
        src = "(func[int] f ((int n)) (if (<= n 0) 0 (+ 1 (f (- n 1))))) (int v (f 3))"
        assert value(src, "v") == 3

    @AS_NAME
    def test_a_text_in_a_motif_reads_the_position_of_the_motif(self):
        accepted(
            "(motif dot ((real size 1)) (as self) (circle c (r size))"
            " (text_ self.name (x self.x) (y (+ self.y 1))))"
            " (scene s (dot d1))"
        )

    def test_a_shape_in_a_motif_that_reads_the_box_of_the_motif(self):
        compile_error(
            "(motif dot ((real size 1)) (as self) (circle c (r size))"
            " (text_ self.name (pos (top self 0.2)))) (scene s (dot d1))"
        )
