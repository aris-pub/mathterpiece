"""Conformance tests of the rule movement-names (docs/spec/time.md)."""

from ._shared import (
    SCENE,
    button,
    compile_error,
    effect,
    mtpc,
    pytest,
    rule,
    target,
)

GROW = "(movement grow c.r (to 2) (duration 1)) "
PULSE = "(animation pulse () (move k (to 1) (duration 1))) "


@rule("movement-names")
class TestMovementNames:
    def test_the_name_of_a_declared_movement(self):
        d = mtpc(button("(in-order grow (wait 1))", SCENE + GROW))
        steps = effect(d)
        assert steps[0] == "in-order"
        assert target(d, steps[1]) == ("c", "r")
        assert steps[1][3] == 1
        assert steps[2] == ["wait", 1]

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.136: the compiler accepts it")
    @pytest.mark.parametrize("effect_", ["(in-order pulse (wait 1))", "pulse"])
    def test_the_name_of_an_animation_with_no_parameters(self, effect_):
        compile_error(button(effect_, PULSE))

    def test_the_name_of_an_animation_with_parameters(self):
        with_default = "(animation ga ((real t 1)) (move k (to t) (duration 1))) "
        no_default = "(animation ga ((real t)) (move k (to t) (duration 1))) "
        mtpc(button("(in-order (ga) (wait 1))", with_default))
        compile_error(button("(in-order ga (wait 1))", with_default))
        compile_error(button("(in-order ga (wait 1))", no_default))
        compile_error(button("(at-once ga (wait 1))", no_default))

    def test_a_name_that_is_not_the_name_of_a_movement(self):
        mtpc(button("(in-order grow (wait 1))", SCENE + GROW))
        compile_error(button("(in-order k (wait 1))", SCENE + GROW))
