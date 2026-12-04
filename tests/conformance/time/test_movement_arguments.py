"""Conformance tests of the rule movement-arguments (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    SCENE,
    accepted,
    button,
    compile_error,
    effect,
    ends,
    moves,
    mtpc,
    pytest,
    rule,
)

NEGATIVE = st.floats(-1e6, -1e-6, allow_nan=False)
POSITIVE = st.floats(0, 1e6, allow_nan=False)


@rule("movement-arguments")
class TestMovementArguments:
    def test_a_to_and_a_duration(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert step[3] == 2
        assert ends(d, step)["to"]["free"] == 1

    def test_a_movement_with_no_to_ends_where_its_target_is_when_it_starts(self):
        d = mtpc(button("(move k (duration 1))"))
        (step,) = moves(effect(d))
        assert ends(d, step)["to"] is None

    def test_a_movement_with_no_ease_and_no_path_moves_straight_at_constant_speed(self):
        d = mtpc(button("(move k (to 1) (duration 1))"))
        (step,) = moves(effect(d))
        assert step[4] == "linear"
        assert ends(d, step)["path"] is None

    def test_the_to_has_the_type_of_the_target(self):
        accepted(button("(move k (to 2) (duration 1))"))
        compile_error(button("(move k (to 'a') (duration 1))"))
        compile_error(button("(move k (to [1 2]) (duration 1))"))

    def test_an_ease(self):
        accepted(button("(move k (to 1) (duration 1) (ease (fn ((unit t)) (* t t))))"))

    def test_an_ease_that_is_not_an_ease(self):
        compile_error(button("(move k (to 1) (duration 1) (ease 3))"))

    def test_a_path(self):
        accepted(button("(move k (to 1) (duration 1) (path (fn ((real a) (real b) (real t)) b)))"))

    def test_lerp_is_a_path(self):
        accepted(button("(move k (to 1) (duration 1) (path lerp))"))

    def test_a_path_whose_type_does_not_fit_the_target(self):
        compile_error(
            button("(move k (to 1) (duration 1) (path (fn ((real a) (real b) (real t)) 'a')))")
        )

    def test_a_lag(self):
        accepted(button("(move k (to 1) (duration 1) (lag 0.25))"))
        accepted(button("(move k (to 1) (duration 1) (lag 0))"))

    def test_a_doc(self):
        accepted(button("(move k (to 1) (duration 1) (doc 'Grows k.'))"))

    def test_an_argument_that_the_signature_does_not_list(self):
        compile_error(button("(move k (to 1) (duration 1) (speed 3))"))

    @examples(30)
    @example(-1.0)
    @given(NEGATIVE)
    def test_a_negative_duration(self, d):
        compile_error(button(f"(move k (to 1) (duration {d!r}))"))

    @examples(30)
    @example(0.0)
    @given(POSITIVE)
    def test_every_duration_of_at_least_0(self, d):
        (step,) = moves(effect(mtpc(button(f"(move k (to 1) (duration {d!r}))"))))
        assert step[3] == d

    @examples(30)
    @example(0.0, -1.0)
    @given(POSITIVE, NEGATIVE)
    def test_a_lag_of_at_least_0_and_a_negative_lag(self, good, bad):
        accepted(button(f"(move k (to 1) (duration 1) (lag {good!r}))"))
        compile_error(button(f"(move k (to 1) (duration 1) (lag {bad!r}))"))


@rule("movement-arguments")
class TestMovementToNone:
    def test_a_movement_to_none_takes_a_duration(self):
        accepted(button("(move none (duration 1))"))

    @pytest.mark.parametrize(
        "argument",
        ["(to 1)", "(ease (fn ((real t)) t))", "(path (fn ((real a) (real b) (real t)) b))"],
    )
    def test_a_movement_to_none_takes_no_to_ease_or_path(self, argument):
        compile_error(button(f"(move none (duration 1) {argument})"))

    def test_a_movement_to_none_takes_a_lag(self):
        accepted(button("(move none (duration 1) (lag 1))"))

    def test_a_movement_to_none_takes_a_doc(self):
        accepted(button("(move none (duration 1) (doc 'A pause.'))"))

    def test_a_target_of_a_shape(self):
        accepted(button("(move c.r (to 2) (duration 1))", SCENE))


@rule("movement-arguments")
@rule("check-bodies-once")
class TestDurationsInTheBodyOfAnAnimation:
    # The body of an animation is checked once, with each parameter ranging over every value of
    # its type, so a duration or a lag that reads a parameter is at least 0 for every value.

    @pytest.mark.parametrize("use", ["", "(button b (a 2))"])
    @pytest.mark.parametrize(
        "movement",
        [
            "(move k (to 1) (duration d))",
            "(move k (to 1) (duration 1) (lag d))",
            "(at-once (defaults (duration d)) (move k (to 1)))",
            "(with-lag (lag d) (move k (to 1) (duration 1)) (move j (to 1) (duration 1)))",
        ],
    )
    def test_a_parameter_that_may_be_below_0(self, movement, use):
        src = f"(real k 0) (real j 0) (animation a ((real d 1)) {movement}) {use}"
        compile_error(src)
        accepted(src.replace("(real d 1)", "(nonneg d 1)"))

    def test_a_duration_of_the_defaults_of_a_group_below_0(self):
        compile_error(button("(at-once (defaults (duration -1)) (move k (to 1)))"))
        compile_error(button("(with-lag (defaults (lag -1)) (move k (to 1)) (move j (to 1)))"))
