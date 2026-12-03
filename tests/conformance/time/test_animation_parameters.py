"""Conformance tests of the rule animation-parameters (docs/spec/time.md)."""

from ._shared import (
    SCENE,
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
    def test_a_movement_may_write_to_an_attribute_of_a_shape_that_is_an_argument(self):
        same_meaning(
            button("(fade c)", SCENE + FADE),
            button("(move c.opacity (to 0) (duration 1))", SCENE + FADE),
        )

    def test_a_parameter_may_be_bound_to_a_number(self):
        accepted(button("(grow 2)", "(animation grow ((real t)) (move k (to t) (duration 1))) "))

    def test_a_movement_may_not_write_to_a_parameter(self):
        accepted(button("(fade c)", SCENE + FADE))
        compile_error(button("(bump k)", BUMP))
        compile_error(button("(bump 1)", BUMP))

    def test_the_default_of_a_parameter_may_be_a_shape(self):
        grow = "(animation grow ((circle q c)) (move q.r (to 2))) "
        for use in ("(grow)", "(grow c)"):
            same_meaning(button(use, SCENE + grow), button("(move c.r (to 2))", SCENE + grow))
        same_meaning(
            button("(grow)", SCENE + grow.replace("circle q c", "circle q g.a")),
            button("(move g.a.r (to 2))", SCENE + grow),
        )
        bound = "(real n 1) (scene s (circle c (r (* 2 n)))) "
        compile_error(button("(grow)", bound + grow))
