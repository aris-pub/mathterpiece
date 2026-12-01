"""Conformance tests of the rule animation-parameters (docs/spec/time.md)."""

from ._shared import (
    PARAMETER_TARGET,
    SCENE,
    TEMPLATE,
    accepted,
    button,
    compile_error,
    rule,
    same_meaning,
)

FADE = "(animation fade ((shape who)) (move who.opacity (to 0) (duration 1))) "
BUMP = "(animation bump ((real t)) (move t (to 2) (duration 1))) "


@rule("animation-parameters")
class TestAnimationParameters:
    @TEMPLATE
    def test_a_movement_may_write_to_an_attribute_of_a_shape_that_is_an_argument(self):
        same_meaning(
            button("(fade c)", SCENE + FADE),
            button("(move c.opacity (to 0) (duration 1))", SCENE + FADE),
        )

    @TEMPLATE
    def test_a_parameter_may_be_bound_to_a_number(self):
        accepted(button("(grow 2)", "(animation grow ((real t)) (move k (to t) (duration 1))) "))

    @PARAMETER_TARGET
    def test_a_movement_may_not_write_to_a_parameter(self):
        accepted(button("(fade c)", SCENE + FADE))
        compile_error(button("(bump k)", BUMP))
        compile_error(button("(bump 1)", BUMP))
