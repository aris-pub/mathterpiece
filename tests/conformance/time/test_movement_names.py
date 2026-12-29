"""Conformance tests of the rule movement-names (docs/spec/time.md)."""

from ._shared import (
    SCENE,
    accepted,
    button,
    compile_error,
    effect,
    group,
    moves,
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
        first, second = group(effect(d))["members"]
        grow = d["objects"][first[2]]
        assert first[0] == "object" and grow["name"] == "grow"
        (step,) = moves(grow["value"])
        assert target(d, step) == ("c", "r") and step["duration"] == 1
        assert second[2]["target"] is None and second[2]["duration"] == 1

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

    @pytest.mark.parametrize("listener", ["on-view", "on-ready", "on-click c", "on-enter c"])
    def test_a_listener_takes_no_name_of_an_animation(self, listener):
        src = "(real k 0) (animation a () (move k (to 1) (duration 1))) (scene s (circle c))"
        compile_error(f"{src} (canvas v s ({listener} a))")
        accepted(f"{src} (canvas v s ({listener} (a)))")
