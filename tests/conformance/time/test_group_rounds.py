"""Conformance tests of the rule group-rounds (docs/spec/time.md).

How the runtime plays each round is checked with the runtime. Version 1 of the .mtpc writes the
rounds of a group as a loop step around it."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import accepted, button, compile_error, effect, group, mtpc, rule

ROUND = "(move k (to 1) (duration 1)) (move k (to 0) (duration 1))"
INSTANT = "(move k (to 1) (duration 0))"


@rule("group-rounds")
class TestGroupRounds:
    def test_rounds_without_end(self):
        movement = effect(mtpc(button(f"(in-order (rounds none) {ROUND})")))
        assert group(movement)["rounds"] is None

    @examples(20)
    @example(2)
    @given(st.integers(2, 1000))
    def test_n_rounds(self, n):
        movement = effect(mtpc(button(f"(in-order (rounds {n}) {ROUND})")))
        assert group(movement)["rounds"] == n

    def test_two_movements_of_different_rounds_never_run_at_the_same_time(self):
        # The jump of the first round, at second 1, comes before the move of the second round.
        accepted(button("(in-order (rounds 2) (move k (to 1) (duration 1)) (jump k 0))"))

    def test_rounds_without_end_of_a_round_of_0_seconds(self):
        accepted(button(f"(in-order (rounds none) {ROUND})"))
        compile_error(button(f"(in-order (rounds none) {INSTANT})"))
        compile_error(button("(in-order (rounds none) (jump k 1) (jump j 1))"))

    @examples(20)
    @example(2)
    @given(st.integers(2, 1000))
    def test_n_rounds_of_0_seconds(self, n):
        accepted(button(f"(in-order (rounds {n}) {ROUND})"))
        compile_error(button(f"(in-order (rounds {n}) {INSTANT})"))

    def test_one_round_of_0_seconds(self):
        accepted(button(f"(in-order (rounds 1) {INSTANT})"))

    def test_a_round_that_never_ends_is_not_a_round_of_0_seconds(self):
        accepted(button(f"(at-once (rounds 2) (in-order (rounds none) {ROUND}) (jump j 1))"))
