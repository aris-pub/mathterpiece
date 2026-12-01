"""Conformance tests of the rule steps-ease (docs/spec/builtins.md).

An ease is a func[unit real] (docs/spec/types.md, the-types), so a test calls it to read its value
at a time t."""

from hypothesis import given
from hypothesis import strategies as st

from ..support import examples
from ._shared import STEPS, Fraction, accepted, compile_error, pytest, rule, value

AMOUNT = st.integers(0, 16).map(lambda n: n / 16)


def at(ease: str, t: float) -> float:
    return value(f"(real v (let ((e {ease})) (e {t!r})))", "v")


def move(ease: str, decls: str = "") -> str:
    return f"{decls} (real a 0) (button b (animation (move a (to 1) (duration 1) (ease {ease}))))"


@rule("steps-ease")
class TestStepsEase:
    @STEPS
    @pytest.mark.parametrize(
        "ease, t, expected",
        [
            ("(steps 4)", 0.0, 0.0),
            ("(steps 4)", 0.3, 0.25),
            ("(steps 4)", 0.5, 0.5),
            ("(steps 4)", 1.0, 1.0),
            ("(steps 4 (at 0))", 0.0, 0.25),
            ("(steps 4 (at 0))", 0.3, 0.5),
            ("(steps 1 (at 0.5))", 0.49, 0.0),
            ("(steps 1 (at 0.5))", 0.5, 1.0),
            ("(steps 2 (at 0.5))", 0.25, 0.5),
            ("(steps 2 (at 0.5))", 0.8, 1.0),
        ],
    )
    def test_values(self, ease, t, expected):
        assert at(ease, t) == expected

    @STEPS
    @examples(200)
    @given(st.integers(1, 10), AMOUNT, AMOUNT)
    def test_the_value_counts_the_times_at_or_before_t(self, n, p, t):
        times = [(k + Fraction(p)) / n for k in range(n)]
        expected = Fraction(sum(1 for x in times if x <= Fraction(t)), n)
        assert at(f"(steps {n} (at {p!r}))", t) == float(expected)

    @STEPS
    def test_steps_is_an_ease(self):
        accepted(move("(steps 3)"))
        accepted(move("(steps 2 (at 0.5))"))

    @pytest.mark.parametrize(
        "decls, ease",
        [
            ("(int n 2 (>= 1) (<= 5))", "(steps n)"),
            ("(real p 0.5 (>= 0) (<= 1))", "(steps 2 (at p))"),
            ("", "(steps 0)"),
            ("", "(steps 1.5)"),
            ("", "(steps 2 (at 2))"),
            ("", "(steps 2 (at -0.5))"),
        ],
    )
    def test_n_and_p_are_known_when_compiling_and_in_their_types(self, decls, ease):
        compile_error(move(ease, decls))
