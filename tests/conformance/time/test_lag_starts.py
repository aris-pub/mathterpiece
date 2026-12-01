"""Conformance tests of the rule lag-starts (docs/spec/time.md).

When each member starts is checked with the runtime. Version 1 of the .mtpc writes a group whose
later members all have the lag 1 as an in-order, and one whose members all have the lag 0 as an
at-once, and writes no other lag."""

from ._shared import (
    GROUPS,
    LAG,
    ROUNDS,
    WITH_LAG,
    accepted,
    button,
    effect,
    mtpc,
    rule,
    same_meaning,
)

TWO = "(move k (to 1) (duration 1)) (move j (to 1) (duration 1))"


@rule("lag-starts")
class TestLagStarts:
    @GROUPS
    def test_an_in_order_plays_its_members_one_after_another(self):
        assert effect(mtpc(button(f"(in-order {TWO})")))[0] == "in-order"

    @GROUPS
    def test_an_at_once_starts_its_members_together(self):
        assert effect(mtpc(button(f"(at-once {TWO})")))[0] == "at-once"

    @WITH_LAG
    def test_any_lag_of_at_least_0(self):
        accepted(
            button(
                "(with-lag (defaults (lag 0.25) (duration 1))"
                " (move k (to 1)) (move j (to 1)) (move none))"
            )
        )
        accepted(button(f"(with-lag (defaults (lag 1.5)) {TWO})"))

    @LAG
    def test_the_lag_of_a_movement_that_is_not_a_member_has_no_effect(self):
        same_meaning(
            button("(move k (to 1) (duration 1) (lag 3))"),
            button("(move k (to 1) (duration 1))"),
        )

    @LAG
    def test_the_lag_of_the_first_member_has_no_effect(self):
        same_meaning(
            button("(in-order (move k (to 1) (duration 1) (lag 3)) (move j (to 1) (duration 1)))"),
            button(f"(in-order {TWO})"),
        )

    @ROUNDS
    def test_a_member_after_a_member_that_never_ends(self):
        endless = "(in-order (rounds none) (move k (to 1) (duration 1)))"
        accepted(button(f"(at-once {endless} (move j (to 1) (duration 1)))"))
        accepted(button(f"(in-order {endless} (move j (to 1) (duration 1)))"))
