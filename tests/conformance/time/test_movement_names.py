"""Conformance tests of the rule movement-names (docs/spec/time.md)."""

from ._shared import (
    MOVEMENT_FORM,
    SCENE,
    TEMPLATE,
    button,
    compile_error,
    effect,
    mtpc,
    rule,
    same_meaning,
    target,
)

GROW = "(movement grow c.r (to 2) (duration 1)) "
PULSE = "(animation pulse () (move k (to 1) (duration 1))) "


@rule("movement-names")
class TestMovementNames:
    @MOVEMENT_FORM
    def test_the_name_of_a_declared_movement(self):
        d = mtpc(button("(in-order grow (wait 1))", SCENE + GROW))
        steps = effect(d)
        assert steps[0] == "in-order"
        assert target(d, steps[1]) == ("c", "r")
        assert steps[1][3] == 1
        assert steps[2] == ["wait", 1]

    @TEMPLATE
    def test_the_name_of_an_animation_with_no_parameters(self):
        same_meaning(
            button("(in-order pulse (wait 1))", PULSE),
            button("(in-order (pulse) (wait 1))", PULSE),
        )

    @MOVEMENT_FORM
    def test_a_name_that_is_not_the_name_of_a_movement(self):
        mtpc(button("(in-order grow (wait 1))", SCENE + GROW))
        compile_error(button("(in-order k (wait 1))", SCENE + GROW))
