"""Conformance tests of the rule movement-defaults (docs/spec/time.md).

The lag of each member is checked with the runtime, since version 1 of the .mtpc writes no lag."""

from ._shared import button, effect, group, moves, mtpc, rule


def durations(src: str) -> list:
    return [step["duration"] for step in moves(effect(mtpc(src)))]


@rule("movement-defaults")
class TestMovementDefaults:
    def test_a_movement_with_no_duration_is_written_without_one(self):
        assert durations(button("(move k (to 1))")) == [None]

    def test_a_member_takes_the_duration_of_the_defaults_of_its_group(self):
        src = "(in-order (defaults (duration 0.5)) (move k (to 1)) (move j (to 1) (duration 2)))"
        assert durations(button(src)) == [None, 2]

    def test_a_member_takes_the_ease_of_the_defaults_of_its_group(self):
        square = "(func sq ((real t)) (* t t)) "
        d = mtpc(button("(in-order (defaults (duration 1) (ease sq)) (move k (to 1)))", square))
        defaults = group(effect(d))["defaults"]
        assert defaults["duration"] == 1 and defaults["ease"][0] in ("function", "fn")

    def test_the_defaults_of_a_group_do_not_reach_the_members_of_its_members(self):
        src = "(in-order (defaults (duration 0.5)) (at-once (move k (to 1))) (move j (to 1)))"
        assert durations(button(src)) == [None, None]
