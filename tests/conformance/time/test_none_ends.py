"""Conformance tests of the rule none-ends (docs/spec/time.md).

A movement with a duration above 0 never starts or ends at none, nor at a list with an item that is
none. A movement of duration 0 may write none."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.compile import prove_forms
from mathterpiece.parse import parse

from ._shared import SCENE, accepted, compile_error, rule

FILLED = "(scene s (circle c (r 1) (fill #'blue') (stroke #'red')))\n"


def none_ends_error(src: str) -> None:
    """The prove step rejects the source by the rule none-ends."""
    with pytest.raises(CompileError) as e:
        prove_forms(parse(src))
    assert "none-ends" in e.value.rules


@rule("none-ends")
class TestNoneEnds:
    def test_a_jump_to_none_of_a_target_that_may_be_none(self):
        accepted("(real|none m 2) (button b (jump m none))")

    def test_a_jump_of_a_fill_to_none(self):
        accepted(SCENE + "(button b (jump c.fill none))")

    def test_a_movement_to_none_of_a_target_that_may_not_be_none(self):
        compile_error("(real m 2) (button b (move m (to none) (duration 1)))")

    def test_a_movement_with_a_duration_to_none(self):
        none_ends_error("(real|none m 2) (button b (move m (to none) (duration 1)))")

    def test_a_movement_of_a_color_to_none(self):
        none_ends_error(SCENE + "(button b (move c.fill (to none) (duration 1)))")

    def test_a_movement_from_a_value_that_is_none(self):
        none_ends_error("(real|none m none) (button b (move m (to 2) (duration 1)))")

    def test_a_movement_with_no_to_from_none(self):
        none_ends_error("(real|none m none) (button b (move m (duration 1)))")

    def test_a_movement_from_none_written_as_a_from(self):
        none_ends_error(FILLED + "(button b (move c.fill (from none) (to #'red') (duration 1)))")

    def test_a_movement_of_a_stroke_that_has_its_default(self):
        none_ends_error(SCENE + "(button b (move c.stroke (to #'red') (duration 1)))")

    def test_a_movement_of_a_stroke_from_transparent(self):
        accepted(
            SCENE + "(button b (move c.stroke (from #'transparent') (to #'red') (duration 1)))"
        )

    def test_a_movement_of_a_fill_that_is_set_and_never_none(self):
        accepted(FILLED + "(button b (move c.fill (to #'red') (duration 1)))")

    def test_a_movement_of_a_fill_that_another_writer_makes_none(self):
        none_ends_error(
            FILLED
            + "(button b (move c.fill (to #'red') (duration 1))) (button z (jump c.fill none))"
        )

    def test_a_fade_out_and_then_a_jump_to_none(self):
        # The button may be pressed again, after the jump made the fill none, so the movement
        # needs a from.
        accepted(
            FILLED + "(button b (in-order (move c.fill (from #'blue') (to #'transparent')"
            " (duration 1)) (jump c.fill none)))"
        )

    def test_a_fade_out_with_no_from_and_then_a_jump_to_none(self):
        none_ends_error(
            FILLED + "(button b (in-order (move c.fill (to #'transparent') (duration 1))"
            " (jump c.fill none)))"
        )

    def test_a_variable_that_another_writer_makes_none(self):
        none_ends_error(
            "(real|none m 2) (button b (move m (to 3) (duration 1))) (button z (jump m none))"
        )

    def test_a_fill_that_a_select_makes_none(self):
        none_ends_error(
            FILLED + "(select p c.fill (opt #'red') (opt none))"
            " (button b (move c.fill (to #'red') (duration 1)))"
        )

    def test_a_fill_that_a_select_never_makes_none(self):
        accepted(
            FILLED + "(select p c.fill (opt #'red') (opt #'green'))"
            " (button b (move c.fill (to #'red') (duration 1)))"
        )

    def test_a_variable_that_no_writer_makes_none(self):
        accepted("(real|none m 2) (button b (move m (to 3) (duration 1)))")

    def test_a_duration_from_the_defaults_of_a_group(self):
        none_ends_error(
            FILLED + "(button b (at-once (defaults (duration 1)) (move c.fill (to none))))"
        )

    def test_a_to_that_may_be_none(self):
        none_ends_error(
            FILLED + "(bool t true) (button b (move c.fill (to (if t #'red' none)) (duration 1)))"
        )

    @pytest.mark.parametrize("use", ["(a #'red')", "(a)", "(a none)"])
    def test_a_parameter_that_sets_the_to(self, use):
        # The body is checked once, for every value of the parameter, and not with the argument
        # of each use (Rule check-bodies-once).
        animation = "(animation a ((color|none to-c none)) (move c.fill (to to-c) (duration 1)))"
        none_ends_error(FILLED + animation + f"(button b {use})")
        accepted(FILLED + animation.replace("color|none", "color").replace(" none)", " #'red')"))

    def test_a_movement_in_an_on_drag(self):
        accepted(
            "(real|none m 2) (scene s (circle c (r 1))) (canvas v s (on-drag c (move m (to none))))"
        )


@rule("none-ends")
class TestNoneItems:
    def test_a_list_that_starts_with_an_item_that_is_none(self):
        none_ends_error(
            "(list[color|none] cs {#'red' none})"
            " (button b (move cs (to {#'blue' #'red'}) (duration 1)))"
        )

    def test_a_list_that_ends_with_an_item_that_is_none(self):
        none_ends_error(
            "(list[color|none] cs {#'red' #'blue'})"
            " (button b (move cs (to {none #'red'}) (duration 1)))"
        )

    def test_a_list_with_no_item_that_is_none(self):
        accepted(
            "(list[color|none] cs {#'red' #'blue'})"
            " (button b (move cs (to {#'blue' #'red'}) (duration 1)))"
        )

    def test_a_jump_to_a_list_with_an_item_that_is_none(self):
        accepted("(list[color|none] cs {#'red' #'blue'}) (button b (jump cs {none #'red'}))")


@rule("none-ends")
class TestContainersOfTheTarget:
    def test_a_group_whose_shapes_have_a_fill(self):
        accepted(
            "(scene s (group g (circle a) (circle e)))"
            " (button b (move g.fill (to #'white') (duration 1)))"
        )

    def test_a_group_with_a_shape_whose_fill_is_none(self):
        none_ends_error(
            "(scene s (group g (circle a) (circle e (fill none))))"
            " (button b (move g.fill (to #'white') (duration 1)))"
        )

    def test_a_motif_whose_shapes_have_a_fill(self):
        accepted(
            "(motif pair ((real u 0)) (circle p (fill #'black')) (circle q))"
            " (scene s (pair duo)) (button b (move duo.fill (to #'white') (duration 1)))"
        )

    def test_a_motif_with_a_shape_whose_fill_is_none(self):
        none_ends_error(
            "(motif pair ((real u 0)) (circle p (fill #'black')) (circle q (fill none)))"
            " (scene s (pair duo)) (button b (move duo.fill (to #'white') (duration 1)))"
        )

    def test_the_background_of_a_term_that_is_set(self):
        accepted(
            "(formula f $'\\term{v}{x}' (term v (background #'transparent')))"
            " (button b (move f.v.background (to #'yellow') (duration 0.2)))"
        )

    def test_the_background_of_a_term_that_has_its_default(self):
        none_ends_error(
            "(formula f $'\\term{v}{x}')"
            " (button b (move f.v.background (to #'yellow') (duration 0.2)))"
        )

    def test_a_variable_with_no_value(self):
        none_ends_error("(real|none m) (button b (move m (to 3) (duration 1)))")

    def test_a_declared_movement_to_none(self):
        none_ends_error(FILLED + "(movement fade c.fill (to none) (duration 1)) (button b fade)")

    def test_a_declared_jump_to_none_is_a_writer(self):
        none_ends_error(
            FILLED + "(movement gone c.fill (to none)) (button b gone)"
            " (button z (move c.fill (to #'blue') (duration 1)))"
        )


@rule("none-ends")
@rule("check-bodies-once")
class TestFunctionBodies:
    # The body of a function is checked once, with each parameter ranging over every value of its
    # type, whether or not a call uses it (Rule check-bodies-once).

    def test_a_function_that_results_in_a_movement_to_none(self):
        none_ends_error(
            FILLED + "(func[movement] fade () (move c.fill (to none) (duration 1)))"
            " (button b (fade))"
        )

    def test_a_function_that_no_call_uses(self):
        none_ends_error(FILLED + "(func[movement] fade () (move c.fill (to none) (duration 1)))")

    def test_an_fn_called_in_a_button(self):
        none_ends_error(FILLED + "(button b ((fn () (move c.fill (to none) (duration 1)))))")

    def test_a_parameter_that_may_be_none_as_the_to(self):
        none_ends_error(
            FILLED + "(func[movement] fade ((color|none k)) (move c.fill (to k) (duration 1)))"
            " (button b (fade #'red'))"
        )

    def test_a_parameter_that_is_never_none_as_the_to(self):
        accepted(
            FILLED + "(func[movement] fade ((color k)) (move c.fill (to k) (duration 1)))"
            " (button b (fade #'red'))"
        )

    def test_a_duration_that_reads_a_parameter(self):
        none_ends_error(
            FILLED + "(func[movement] fade ((nonneg d)) (move c.fill (to none) (duration d)))"
            " (button b (fade 0))"
        )

    def test_a_movement_of_duration_0_to_none(self):
        accepted(
            FILLED + "(func[movement] gone () (move c.fill (to none) (duration 0)))"
            " (button b (gone))"
        )

    def test_a_movement_of_a_stroke_that_has_its_default(self):
        none_ends_error(
            SCENE + "(func[movement] show () (move c.stroke (to #'red') (duration 1)))"
            " (button b (show))"
        )

    def test_a_movement_of_a_stroke_from_transparent(self):
        accepted(
            SCENE + "(func[movement] show () (move c.stroke (from #'transparent') (to #'red')"
            " (duration 1))) (button b (show))"
        )

    def test_a_duration_from_the_defaults_of_a_group(self):
        none_ends_error(
            FILLED + "(func[movement] fade () (at-once (defaults (duration 1))"
            " (move c.fill (to none))))"
        )

    def test_a_function_that_makes_a_fill_none_is_a_writer(self):
        none_ends_error(
            FILLED + "(func[movement] gone () (move c.fill (to none))) (button z (gone))"
            " (button b (move c.fill (to #'red') (duration 1)))"
        )

    def test_an_animation_that_only_a_function_plays(self):
        none_ends_error(
            FILLED + "(animation fade ((color|none to-c #'red')) (move c.fill (to to-c)"
            " (duration 1))) (button z (fade #'red'))"
            " (func[movement] clear () (fade none))"
        )


@rule("none-ends")
@rule("check-bodies-once")
class TestAnimationsThatNothingPlays:
    # An animation that nothing plays is checked once, with each parameter ranging over every
    # value of its type (Rule check-bodies-once).

    def test_a_parameter_that_may_be_none_as_the_to(self):
        none_ends_error(
            FILLED + "(animation a ((color|none to-c none)) (move c.fill (to to-c) (duration 1)))"
        )

    def test_a_parameter_that_is_never_none_as_the_to(self):
        accepted(
            FILLED + "(animation a ((color to-c #'red')) (move c.fill (to to-c) (duration 1)))"
        )

    def test_a_duration_that_reads_a_parameter(self):
        none_ends_error(
            FILLED + "(animation a ((nonneg d 1)) (move c.fill (to none) (duration d)))"
        )

    def test_a_stroke_that_has_its_default(self):
        none_ends_error(
            SCENE + "(animation fade ((nonneg d 1)) (move c.stroke (to #'red') (duration d)))"
        )

    def test_a_duration_of_0_that_reads_no_parameter(self):
        accepted(FILLED + "(animation a ((color|none to-c none)) (move c.fill (to to-c)))")

    def test_an_animation_that_a_button_plays_is_checked_once(self):
        none_ends_error(
            FILLED + "(animation a ((color|none to-c none)) (move c.fill (to to-c) (duration 1)))"
            " (button b (a #'red'))"
        )

    def test_a_target_that_reads_a_parameter_is_checked_for_each_shape(self):
        # The stroke of e is none until something writes to it, so a body that may move it is a
        # compile error, even when the button plays it with c.
        src = (
            "(scene s (circle c (r 1) (stroke #'blue')) (circle e (r 1)))"
            " (animation a ((circle w)) (move w.stroke (to #'red') (duration 1))) (button b (a c))"
        )
        none_ends_error(src)
        accepted(src.replace("(circle e (r 1))", "(circle e (r 1) (stroke #'blue'))"))
