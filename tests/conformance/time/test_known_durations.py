"""Conformance tests of the rule known-durations (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    LAG,
    ROUNDS,
    SCENE,
    accepted,
    button,
    compile_error,
    effect,
    moves,
    mtpc,
    pytest,
    rule,
)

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
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", "(real a 1 (const)) "))
        (step,) = moves(effect(d))
        assert step[3] == 2

    @examples(30)
    @example(0.0)
    @given(st.floats(0, 1e6, allow_nan=False))
    def test_every_known_duration_is_written(self, a):
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", f"(real a {a!r} (const)) "))
        (step,) = moves(effect(d))
        assert step[3] == 2 * a

    @LAG
    def test_a_lag_that_is_not_known_when_compiling(self):
        accepted(button("(move k (to 1) (duration 1) (lag a))", "(real a 1 (const)) "))
        compile_error(button("(move k (to 1) (duration 1) (lag a))", "(real a 1) "))

    @ROUNDS
    def test_rounds_that_are_not_known_when_compiling(self):
        accepted(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n 2 (const)) "))
        compile_error(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n 2) "))

    @pytest.mark.parametrize("before,expression", UNKNOWN)
    def test_the_to_may_read_any_container(self, before, expression):
        accepted(button(f"(move k (to {expression}) (duration 1))", before))
