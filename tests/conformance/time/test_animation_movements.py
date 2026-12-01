"""Conformance tests of the rule animation-movements (docs/spec/time.md)."""

from ._shared import (
    DICE_ROLL,
    TEMPLATE,
    TEMPLATE_ARGUMENT,
    accepted,
    button,
    compile_error,
    effect,
    mtpc,
    rule,
    same_meaning,
)

PULSE = "(animation pulse ((real t) (real u 1)) (move k (to u) (duration t))) "
GROW = "(animation grow ((real t)) (move k (to t) (duration 1))) "
SLOW = "(animation slow ((real t)) (move k (to 1) (duration t))) "


@rule("animation-movements")
class TestAnimationMovements:
    @TEMPLATE
    def test_a_use_is_the_body_with_each_parameter_replaced_by_its_argument(self):
        same_meaning(button("(pulse 2 3)", PULSE), button("(move k (to 3) (duration 2))", PULSE))

    @TEMPLATE
    def test_a_parameter_with_no_argument_is_replaced_by_its_default(self):
        same_meaning(button("(pulse 2)", PULSE), button("(move k (to 1) (duration 2))", PULSE))

    @TEMPLATE
    def test_a_use_gives_an_argument_for_each_parameter_up_to_the_last_with_no_default(self):
        accepted(button("(pulse 2)", PULSE))
        compile_error(button("(pulse)", PULSE))

    @TEMPLATE
    def test_a_use_gives_at_most_one_argument_for_each_parameter(self):
        accepted(button("(pulse 2 3)", PULSE))
        compile_error(button("(pulse 2 3 4)", PULSE))

    @TEMPLATE
    def test_the_type_of_an_argument_is_a_subtype_of_the_type_of_its_parameter(self):
        accepted(button("(pulse 2 3)", PULSE))
        compile_error(button("(pulse 'a')", PULSE))
        compile_error(button("(pulse 2 [1 2])", PULSE))

    @TEMPLATE_ARGUMENT
    def test_an_argument_known_only_while_drawing_in_a_to(self):
        accepted(button("(grow (* 2 a))", "(real a 1) " + GROW))

    @TEMPLATE
    def test_an_argument_known_only_while_drawing_in_a_duration(self):
        accepted(button("(slow (* 2 a))", "(real a 1 (const)) " + SLOW))
        compile_error(button("(slow (* 2 a))", "(real a 1) " + SLOW))

    @TEMPLATE
    def test_a_use_written_as_a_member_of_a_group_is_one_member(self):
        steps = effect(mtpc(button("(in-order (pulse 2) (move j (to 1) (duration 1)))", PULSE)))
        assert steps[0] == "in-order"
        assert len(steps) == 3
        assert steps[1][0] == "move"

    @TEMPLATE
    def test_a_body_may_not_hold_a_use_of_its_own_animation(self):
        accepted(
            button(
                "(outer)",
                "(animation inner () (move k (to 1) (duration 1))) (animation outer () (inner)) ",
            )
        )
        compile_error(button("(pulse 1)", "(animation pulse ((real t)) (pulse t)) "))

    def test_a_body_may_not_hold_a_use_of_its_own_animation_through_another(self):
        compile_error(button("(ping)", "(animation ping () (pong)) (animation pong () (ping)) "))

    @DICE_ROLL
    def test_dice_roll_with_no_argument(self):
        accepted("(import rand dice-roll) (button b (dice-roll))")
