"""Conformance tests of the rule discrete-targets (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import DISCRETE, JUMP, SCENE, accepted, compile_error, pytest, rule

DISCRETE_TARGETS = [
    ("(bool shown false)", "shown", "true"),
    ("(string w 'a')", "w", "'b'"),
    ("(bool|none shown false)", "shown", "true"),
]

GRADUAL_TARGETS = [
    ("(real k 0)", "k", "1"),
    ("(int n 0)", "n", "3"),
    ("(point p [0 0])", "p", "[1 1]"),
    (SCENE, "c.fill", "#'blue'"),
    ("(real|none m 2)", "m", "none"),
    ("(list[real] xs {0 1})", "xs", "{1 2}"),
    ("(list[point] ps {[0 0]})", "ps", "{[1 1]}"),
]


@rule("discrete-targets")
class TestDiscreteTargets:
    @pytest.mark.parametrize("decl,name,to", DISCRETE_TARGETS)
    def test_a_discrete_target_takes_a_duration_of_0(self, decl, name, to):
        accepted(f"{decl} (button b (move {name} (to {to}) (duration 0)))")

    @JUMP
    def test_a_jump_of_a_bool(self):
        accepted("(bool shown false) (button b (jump shown true))")

    @DISCRETE
    @pytest.mark.parametrize("decl,name,to", DISCRETE_TARGETS)
    def test_a_discrete_target_takes_no_other_duration(self, decl, name, to):
        compile_error(f"{decl} (button b (move {name} (to {to}) (duration 1)))")

    @DISCRETE
    @examples(20)
    @example(0.5)
    @given(st.floats(1e-3, 1e3, allow_nan=False))
    def test_every_duration_above_0(self, duration):
        compile_error(
            f"(bool shown false) (button b (move shown (to true) (duration {duration!r})))"
        )

    @pytest.mark.parametrize("decl,name,to", GRADUAL_TARGETS)
    def test_a_number_a_point_a_color_and_none_take_any_duration(self, decl, name, to):
        accepted(f"{decl} (button b (move {name} (to {to}) (duration 1)))")
