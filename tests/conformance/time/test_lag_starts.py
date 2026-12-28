"""Conformance tests of the rule lag-starts (docs/spec/time.md).

When each member starts is checked with the runtime. Version 1 of the .mtpc writes a group whose
later members all have the lag 1 as an in-order, and one whose members all have the lag 0 as an
at-once, and writes no other lag."""

from ._shared import accepted, button, effect, group, moves, mtpc, rule

TWO = "(move k (to 1) (duration 1)) (move j (to 1) (duration 1))"


@rule("lag-starts")
class TestLagStarts:
    def test_an_in_order_plays_its_members_one_after_another(self):
        assert group(effect(mtpc(button(f"(in-order {TWO})"))))["defaults"]["lag"] == 1

    def test_an_at_once_starts_its_members_together(self):
        assert group(effect(mtpc(button(f"(at-once {TWO})"))))["defaults"]["lag"] == 0

    def test_any_lag_of_at_least_0(self):
        accepted(
            button(
                "(with-lag (defaults (lag 0.25) (duration 1))"
                " (move k (to 1)) (move j (to 1)) (move none))"
            )
        )
        accepted(button(f"(with-lag (defaults (lag 1.5)) {TWO})"))

    def test_a_member_after_a_member_that_never_ends(self):
        endless = "(in-order (rounds none) (move k (to 1) (duration 1)))"
        accepted(button(f"(at-once {endless} (move j (to 1) (duration 1)))"))
        accepted(button(f"(in-order {endless} (move j (to 1) (duration 1)))"))


@rule("lag-starts")
class TestTheLagOfAMember:
    def test_the_lag_of_the_defaults(self):
        d = mtpc(button(f"(with-lag (defaults (lag 0.25)) {TWO})"))
        assert group(effect(d))["defaults"]["lag"] == 0.25

    def test_the_lag_written_on_a_member(self):
        d = mtpc(
            button(
                "(with-lag (move k (to 1) (duration 2)) (move j (to 1) (duration 1) (lag 0.25)))"
            )
        )
        assert [m["lag"] for m in moves(effect(d))] == [None, 0.25]
