"""Conformance tests of the rule with-lag-signature (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    GROUPS,
    SCENE,
    WITH_LAG,
    accepted,
    button,
    compile_error,
    effect,
    moves,
    mtpc,
    pytest,
    rule,
    same_meaning,
    target,
)

TWO = "(move k (to 1) (duration 1)) (move j (to 1) (duration 1))"


@rule("with-lag-signature")
class TestWithLagSignature:
    @WITH_LAG
    def test_every_argument(self):
        accepted(
            button(
                "(with-lag (lag 0.5) (rounds 2)"
                " (defaults (duration 1) (ease (fn ((real t)) t)) (lag 0.25))"
                f" (doc 'Two moves.') {TWO})"
            )
        )

    @WITH_LAG
    def test_no_arguments_and_no_members(self):
        accepted(button(f"(with-lag {TWO})"))
        accepted(button("(with-lag)"))

    @WITH_LAG
    def test_a_member_that_is_a_movement_group(self):
        accepted(button(f"(with-lag (move k (to 1) (duration 1)) (with-lag {TWO}))"))

    @WITH_LAG
    @pytest.mark.parametrize("member", ["3", "k", "(circle q (r 1))"])
    def test_a_member_that_is_not_a_movement(self, member):
        accepted(button(f"(with-lag {TWO})"))
        compile_error(button(f"(with-lag {TWO} {member})"))

    @WITH_LAG
    def test_defaults_holds_at_least_one_item(self):
        accepted(button(f"(with-lag (defaults (duration 1)) {TWO})"))
        compile_error(button(f"(with-lag (defaults) {TWO})"))

    @WITH_LAG
    @pytest.mark.parametrize("item", ["(to 1)", "(path (fn ((real a) (real b) (real t)) b))"])
    def test_defaults_holds_only_durations_eases_and_lags(self, item):
        accepted(button(f"(with-lag (defaults (duration 1)) {TWO})"))
        compile_error(button(f"(with-lag (defaults {item}) {TWO})"))

    @WITH_LAG
    @examples(20)
    @example(1, 0)
    @given(st.integers(1, 1000), st.integers(-1000, 0))
    def test_rounds_is_an_int_of_at_least_1(self, good, bad):
        accepted(button(f"(with-lag (rounds {good}) {TWO})"))
        compile_error(button(f"(with-lag (rounds {bad}) {TWO})"))

    @WITH_LAG
    def test_rounds_is_an_int_or_none(self):
        accepted(button(f"(with-lag (rounds none) {TWO})"))
        compile_error(button(f"(with-lag (rounds 1.5) {TWO})"))

    @WITH_LAG
    def test_the_lag_of_the_group_is_at_least_0(self):
        accepted(button(f"(with-lag (lag 0) {TWO})"))
        compile_error(button(f"(with-lag (lag -1) {TWO})"))

    @WITH_LAG
    def test_in_order_and_at_once_are_with_lag_with_a_lag_of_1_and_of_0(self):
        same_meaning(button(f"(in-order {TWO})"), button(f"(with-lag (defaults (lag 1)) {TWO})"))
        same_meaning(button(f"(at-once {TWO})"), button(f"(with-lag (defaults (lag 0)) {TWO})"))
        same_meaning(
            button(f"(in-order (defaults (duration 2)) {TWO})"),
            button(f"(with-lag (defaults (duration 2) (lag 1)) {TWO})"),
        )

    @GROUPS
    def test_an_in_order_of_a_wait_and_a_jump(self):
        accepted("(bool shown false) (button b (in-order (wait 1) (jump shown true)))")

    @GROUPS
    def test_a_foreach_adds_each_of_its_copies_as_a_member_in_order(self):
        d = mtpc(SCENE + "(button b (at-once (foreach d {a e} (move d.r (to 0) (duration 1)))))")
        assert [target(d, step) for step in moves(effect(d))] == [("a", "r"), ("e", "r")]
