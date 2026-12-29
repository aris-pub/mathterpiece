"""Conformance tests of the rule movement-signatures (docs/spec/time.md)."""

from ._shared import (
    SCENE,
    accepted,
    button,
    compile_error,
    effect,
    moves,
    mtpc,
    rejected,
    rule,
    target,
)

GROW = "(movement grow c.r (to 2) (duration 1))\n"


@rule("movement-signatures")
class TestMovementSignatures:
    def test_movement_declares_a_named_movement(self):
        d = mtpc(button("grow", SCENE + GROW))
        assert effect(d)[0] == "object"
        (step,) = moves(d["objects"][effect(d)[2]]["value"])
        assert target(d, step) == ("c", "r")
        assert step["duration"] == 1
        assert step["to"][2] == 2

    def test_movement_is_a_top_level_form(self):
        accepted(SCENE + GROW)
        rejected("(scene s (circle c (r 1)) (movement grow c.r (to 2) (duration 1)))")

    def test_movement_takes_a_name_and_a_target(self):
        accepted(SCENE + GROW)
        compile_error(SCENE + "(movement c.r (to 2) (duration 1))")

    def test_a_movement_to_none(self):
        accepted("(movement pause none (duration 1))")

    def test_move_results_in_a_movement_with_no_name(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert target(d, step) == ("k", None)
        assert effect(d)[0] == "move"

    def test_move_takes_no_name(self):
        compile_error(button("(move j k (to 1) (duration 2))"))

    def test_move_to_none(self):
        accepted(button("(move none (duration 1))"))
