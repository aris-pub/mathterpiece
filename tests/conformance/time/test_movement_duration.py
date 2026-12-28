"""Conformance tests of the rule movement-duration (docs/spec/time.md)."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import K, accepted, compile_error, mtpc, obj, rule, value

A = "(move k (to 1) (duration 1))"
B = "(move j (to 1) (duration 2))"


def duration(movement: str, result: str = "real") -> object:
    return value(f"{K}({result} d (let ((m {movement})) m.duration))", "d")


@rule("movement-duration")
class TestMovementDuration:
    def test_the_duration_of_a_declared_movement(self):
        assert value(f"{K}(movement m k (to 1) (duration 3)) (real d m.duration)", "d") == 3

    def test_the_duration_of_a_move(self):
        assert duration("(move k (to 1) (duration 3))") == 3

    def test_the_duration_of_a_move_with_no_duration(self):
        assert duration("(move k (to 1))") == 0

    def test_an_in_order_lasts_as_long_as_its_members_together(self):
        assert duration(f"(in-order {A} {B})") == 3

    def test_an_at_once_lasts_as_long_as_its_longest_member(self):
        assert duration(f"(at-once {A} {B})") == 2

    @examples(20)
    @example(2)
    @given(st.integers(1, 1000))
    def test_a_group_of_n_rounds_lasts_n_times_as_long_as_one_round(self, n):
        assert duration(f"(in-order (rounds {n}) {A} {B})") == 3 * n

    def test_a_group_that_loops_without_end_has_none(self):
        endless = f"(in-order (rounds none) {A})"
        assert duration(endless, "real|none") is None
        compile_error(f"{K}(real d (let ((m {endless})) m.duration))")

    def test_a_group_whose_round_never_ends_has_none(self):
        endless = f"(at-once (rounds 2) (in-order (rounds none) {A}) {B})"
        assert duration(endless, "real|none") is None

    @pytest.mark.parametrize("read", ["(forever)"])
    @pytest.mark.parametrize("e", ["{}.duration", "(+ 1 {}.duration)", "(+ k {}.duration)"])
    def test_the_duration_of_an_animation_that_never_ends(self, read, e):
        e = f"(let ((m X)) {e.format('m')})"
        src = f"{K}(animation forever () (in-order (rounds none) {A})) (button b (forever)) "
        src += f"(real|none d {e.replace('X', read)})"
        accepted(src)
        compile_error(src.replace("real|none d", "real d"))

    def test_a_default_for_the_duration_of_an_animation_that_never_ends(self):
        src = f"{K}(animation forever () (in-order (rounds none) {A})) (button b (forever)) "
        assert value(src + "(real d (let ((m (forever))) (or? m.duration 10)))", "d") == 10
        accepted(src + "(real d (let ((m (forever))) (or? m.duration k)))")

    @pytest.mark.parametrize("read", ["(grow)"])
    def test_the_duration_of_a_use_of_an_animation(self, read):
        e = f"(let ((m {read})) m.duration)"
        assert value(f"{K}(animation grow () {A}) (real d {e})", "d") == 1

    def test_the_duration_in_an_expression_that_reads_a_container(self):
        d = mtpc(f"{K}(real d (let ((m {B})) (+ k m.duration)))")
        _, _, _, (_, seconds), _ = obj(d, "d")["value"]["bound"]
        assert seconds[0] == "value" and seconds[-1] == 2

    def test_the_name_of_an_animation_is_no_movement(self):
        compile_error(f"{K}(animation grow () {A}) (real d grow.duration)")

    def test_duration_is_const(self):
        grow = f"{K}(movement grow k (to 1) (duration 3)) "
        accepted(grow + "(button b grow)")
        compile_error(grow + "(button b (move grow.duration (to 1) (duration 0)))")
