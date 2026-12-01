"""Conformance tests of the rule movement-value (docs/spec/time.md).

What a movement writes at each instant is checked with the runtime. The compiler writes into the
.mtpc the duration of each movement and an expression for its to, which the runtime reads when the
movement starts."""

from ._shared import JUMP, button, effect, ends, moves, mtpc, rule, target


@rule("movement-value")
class TestMovementValue:
    def test_the_duration_and_the_to(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert target(d, step) == ("k", None)
        assert step[3] == 2
        assert ends(d, step)["to"]["free"] == 1

    def test_x0_is_the_value_of_the_target_when_the_movement_starts(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert ends(d, step)["from"] is None

    def test_x1_is_read_when_the_movement_starts(self):
        d = mtpc(button("(move k (to j) (duration 2))"))
        (step,) = moves(effect(d))
        to = ends(d, step)["to"]
        assert "bound" in to
        assert to["deps"] == [[d["names"]["j"], None]]

    @JUMP
    def test_a_jump_is_a_movement_of_duration_0(self):
        d = mtpc(button("(jump k 3)"))
        (step,) = moves(effect(d))
        assert step[3] == 0
        assert ends(d, step)["to"]["free"] == 3
