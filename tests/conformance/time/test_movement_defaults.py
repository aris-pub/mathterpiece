"""Conformance tests of the rule movement-defaults (docs/spec/time.md).

The lag of each member is checked with the runtime, since version 1 of the .mtpc writes no lag."""

from ._shared import (
    GROUPS,
    MEMBER_DEFAULTS,
    NO_DURATION,
    button,
    effect,
    moves,
    mtpc,
    rule,
    same_meaning,
)


def durations(src: str) -> list:
    return [step[3] for step in moves(effect(mtpc(src)))]


@rule("movement-defaults")
class TestMovementDefaults:
    @NO_DURATION
    def test_the_default_duration_is_0(self):
        assert durations(button("(move k (to 1))")) == [0]

    @GROUPS
    def test_a_member_takes_the_duration_of_the_defaults_of_its_group(self):
        src = "(in-order (defaults (duration 0.5)) (move k (to 1)) (move j (to 1) (duration 2)))"
        assert durations(button(src)) == [0.5, 2]

    @GROUPS
    def test_a_member_takes_the_ease_of_the_defaults_of_its_group(self):
        square = "(func sq ((real t)) (* t t)) "
        same_meaning(
            button(
                "(in-order (defaults (duration 1) (ease sq)) (move k (to 1)) (move j (to 1)))",
                square,
            ),
            button(
                "(in-order (defaults (duration 1))"
                " (move k (to 1) (ease sq)) (move j (to 1) (ease sq)))",
                square,
            ),
        )

    @MEMBER_DEFAULTS
    def test_the_defaults_of_a_group_do_not_reach_the_members_of_its_members(self):
        src = "(in-order (defaults (duration 0.5)) (at-once (move k (to 1))) (move j (to 1)))"
        assert durations(button(src)) == [0, 0.5]
