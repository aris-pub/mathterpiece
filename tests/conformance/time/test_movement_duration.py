"""Conformance tests of the rule movement-duration (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    GROUPS,
    MOVE_VALUE,
    MOVEMENT_FORM,
    NO_DURATION,
    ROUNDS,
    K,
    accepted,
    compile_error,
    rule,
    value,
)

A = "(move k (to 1) (duration 1))"
B = "(move j (to 1) (duration 2))"


def duration(movement: str, result: str = "real") -> object:
    return value(f"{K}({result} d (let ((m {movement})) m.duration))", "d")


@rule("movement-duration")
class TestMovementDuration:
    @MOVEMENT_FORM
    def test_the_duration_of_a_declared_movement(self):
        assert value(f"{K}(movement m k (to 1) (duration 3)) (real d m.duration)", "d") == 3

    @MOVE_VALUE
    def test_the_duration_of_a_move(self):
        assert duration("(move k (to 1) (duration 3))") == 3

    @NO_DURATION
    def test_the_duration_of_a_move_with_no_duration(self):
        assert duration("(move k (to 1))") == 0

    @GROUPS
    def test_an_in_order_lasts_as_long_as_its_members_together(self):
        assert duration(f"(in-order {A} {B})") == 3

    @GROUPS
    def test_an_at_once_lasts_as_long_as_its_longest_member(self):
        assert duration(f"(at-once {A} {B})") == 2

    @ROUNDS
    @examples(20)
    @example(2)
    @given(st.integers(1, 1000))
    def test_a_group_of_n_rounds_lasts_n_times_as_long_as_one_round(self, n):
        assert duration(f"(in-order (rounds {n}) {A} {B})") == 3 * n

    @ROUNDS
    def test_a_group_that_loops_without_end_has_none(self):
        endless = f"(in-order (rounds none) {A})"
        assert duration(endless, "real|none") is None
        compile_error(f"{K}(real d (let ((m {endless})) m.duration))")

    @ROUNDS
    def test_a_group_whose_round_never_ends_has_none(self):
        endless = f"(at-once (rounds 2) (in-order (rounds none) {A}) {B})"
        assert duration(endless, "real|none") is None

    @MOVEMENT_FORM
    def test_duration_is_const(self):
        grow = f"{K}(movement grow k (to 1) (duration 3)) "
        accepted(grow + "(button b grow)")
        compile_error(grow + "(button b (move grow.duration (to 1) (duration 0)))")
