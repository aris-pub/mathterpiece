"""Conformance tests of the rule animation-movements (docs/spec/time.md)."""

from ._shared import (
    accepted,
    button,
    compile_error,
    effect,
    mtpc,
    pytest,
    rule,
    same_meaning,
)

PULSE = "(animation pulse ((nonneg t) (real u 1)) (move k (to u) (duration t))) "
GROW = "(animation grow ((real t)) (move k (to t) (duration 1))) "
SLOW = "(animation slow ((nonneg t)) (move k (to 1) (duration t))) "


@rule("animation-movements")
class TestAnimationMovements:
    def test_a_use_is_the_body_with_each_parameter_replaced_by_its_argument(self):
        same_meaning(button("(pulse 2 3)", PULSE), button("(move k (to 3) (duration 2))", PULSE))

    def test_a_parameter_with_no_argument_is_replaced_by_its_default(self):
        same_meaning(button("(pulse 2)", PULSE), button("(move k (to 1) (duration 2))", PULSE))

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.110: (pulse) is a compile error")
    def test_a_parameter_with_no_default_and_no_argument_holds_the_default_of_its_type(self):
        same_meaning(button("(pulse)", PULSE), button("(pulse 0)", PULSE))

    def test_a_use_gives_at_most_one_argument_for_each_parameter(self):
        accepted(button("(pulse 2 3)", PULSE))
        compile_error(button("(pulse 2 3 4)", PULSE))

    def test_the_type_of_an_argument_is_a_subtype_of_the_type_of_its_parameter(self):
        accepted(button("(pulse 2 3)", PULSE))
        compile_error(button("(pulse 'a')", PULSE))
        compile_error(button("(pulse 2 [1 2])", PULSE))

    def test_an_argument_known_only_while_drawing_in_a_to(self):
        accepted(button("(grow (* 2 a))", "(real a 1) " + GROW))

    def test_an_argument_known_only_while_drawing_in_a_duration(self):
        accepted(button("(slow (* 2 a))", "(real a const@1) " + SLOW))
        compile_error(button("(slow (* 2 a))", "(real a 1) " + SLOW))

    def test_a_use_written_as_a_member_of_a_group_is_one_member(self):
        steps = effect(mtpc(button("(in-order (pulse 2) (move j (to 1) (duration 1)))", PULSE)))
        assert steps[0] == "in-order"
        assert len(steps) == 3
        assert steps[1][0] == "move"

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

    @pytest.mark.parametrize(
        ("use", "move"),
        [
            ("(an)", "(move k (to 1) (duration 0))"),
            ("(at p)", "(move k (to p.x) (duration 0))"),
        ],
    )
    def test_a_use_as_the_movement_of_an_on_drag(self, use, move):
        before = (
            "(real k 0) (scene s (circle c (r 1)))"
            " (animation an () (move k (to 1) (duration 0)))"
            " (animation at ((point q)) (move k (to q.x) (duration 0)))"
        )
        same_meaning(
            f"{before} (canvas v s (on-drag c (as p) {use}))",
            f"{before} (canvas v s (on-drag c (as p) {move}))",
        )

    def test_dice_roll_with_no_argument(self):
        accepted("(import rand dice-roll) (button b (dice-roll))")
