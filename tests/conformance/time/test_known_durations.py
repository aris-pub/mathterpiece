"""Conformance tests of the rule known-durations (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import SCENE, accepted, button, compile_error, effect, moves, mtpc, pytest, rule

UNKNOWN = [
    ("(real a 1) ", "(* 2 a)"),
    (SCENE, "c.r"),
    ("(import rand rand) (rand-seed sd 1) ", "(rand 1 2)"),
]


@rule("known-durations")
class TestKnownDurations:
    @pytest.mark.parametrize("before,expression", UNKNOWN)
    def test_a_duration_that_is_not_known_when_compiling(self, before, expression):
        compile_error(button(f"(move k (to 1) (duration {expression}))", before))

    def test_a_duration_that_is_known_when_compiling(self):
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", "(real a const@1) "))
        (step,) = moves(effect(d))
        assert step["duration"] == 2

    @examples(30)
    @example(0.0)
    @given(st.floats(0, 1e6, allow_nan=False))
    def test_every_known_duration_is_written(self, a):
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", f"(real a const@{a!r}) "))
        (step,) = moves(effect(d))
        assert step["duration"] == 2 * a

    def test_a_lag_that_is_not_known_when_compiling(self):
        accepted(button("(move k (to 1) (duration 1) (lag a))", "(real a const@1) "))
        compile_error(button("(move k (to 1) (duration 1) (lag a))", "(real a 1) "))

    def test_rounds_that_are_not_known_when_compiling(self):
        accepted(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n const@2) "))
        compile_error(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n 2) "))

    @pytest.mark.parametrize("before,expression", UNKNOWN)
    def test_the_to_may_read_any_container(self, before, expression):
        accepted(button(f"(move k (to {expression}) (duration 1))", before))

    @pytest.mark.parametrize("head", ["with-lag", "in-order", "at-once"])
    @pytest.mark.parametrize("item", ["(rounds {})", "(lag {})", "(defaults (duration {}))"])
    def test_the_times_of_a_movement_group(self, head, item):
        group = f"({head} {item.format('n')} (move k (to 1)) (move j (to 0) (duration 1)))"
        compile_error(button(group, "(int n 1 (>= 1) (<= 5)) "))
        compile_error(button(group, "(int m 1 (>= 1) (<= 5)) (int n const@m (>= 1)) "))
        accepted(button(group, "(int n const@1) "))

    def test_the_lag_in_the_defaults_of_a_movement_group(self):
        group = "(with-lag (defaults (lag n)) (move k (to 1) (duration 1)) (move j (to 0)))"
        compile_error(button(group, "(real n 1 (>= 1) (<= 5)) "))
        accepted(button(group, "(real n const@1) "))

    @pytest.mark.parametrize("item", ["(rounds n)", "(lag n)", "(defaults (duration n))"])
    def test_a_movement_group_in_the_body_of_an_animation(self, item):
        before = (
            "(int m 1 (>= 1) (<= 5)) (int c const@2)"
            f" (animation a (((int (>= 1)) n)) (with-lag {item} (move k (to 1) (duration 1))))"
        )
        accepted(button("(a 2)", before))
        accepted(button("(a c)", before))
        compile_error(button("(a m)", before))

    def test_a_movement_group_in_a_foreach(self):
        group = "(in-order (foreach i 2 (with-lag (rounds (+ i 1)) (move k (to 1) (duration 1)))))"
        accepted(button(group))


@rule("known-durations")
class TestAFunctionThatCallsItself:
    F = (
        "(int n 3 (>= 0) (<= 9)) (func[movement] f ((int i))"
        " (if (<= i 0) (move k (to 0) (duration 1)) {})) "
    )

    @pytest.mark.parametrize(
        "more",
        [
            "(f (- i 1))",
            "(at-once (move j (to i) (duration 1)) (f (- i 1)))",
            "(in-order (move j (to i)) (f (- i 1)))",
            "(if (= i 1) (move j (to 1) (duration 1)) (f (- i 1)))",
        ],
    )
    def test_every_call_lasts_the_same_time(self, more):
        accepted(button("(f n)", self.F.format(more)))

    @pytest.mark.parametrize("use", ["(f n)", "(f 3)", "(move j (to 1))"])
    @pytest.mark.parametrize(
        "more",
        [
            "(in-order (move j (to i) (duration 1)) (f (- i 1)))",
            "(in-order (wait 1) (if (= i 1) (move j (to 1) (duration 1)) (f (- i 1))))",
            "(if (= i 1) (move j (to 1) (duration 2)) (f (- i 1)))",
        ],
    )
    def test_calls_that_last_longer_with_more_steps(self, more, use):
        compile_error(button(use, self.F.format(more)))
