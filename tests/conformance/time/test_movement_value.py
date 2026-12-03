"""Conformance tests of the rule movement-value (docs/spec/time.md).

What a movement writes at each instant is checked with the runtime. The compiler writes into the
.mtpc the duration of each movement and an expression for its to, which the runtime reads when the
movement starts."""

from ._shared import button, effect, ends, moves, mtpc, rule, target


@rule("movement-value")
class TestMovementValue:
    def test_the_duration_and_the_to(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert target(d, step) == ("k", None)
        assert step[3] == 2
        assert ends(d, step)["to"]["free"] == 1

    def test_x0_is_the_value_of_the_target_when_the_movement_starts(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert ends(d, step)["from"] is None

    def test_x1_is_read_when_the_movement_starts(self):
        d = mtpc(button("(move k (to j) (duration 2))"))
        (step,) = moves(effect(d))
        to = ends(d, step)["to"]
        assert "bound" in to
        assert to["deps"] == [[d["names"]["j"], None]]

    def test_a_jump_is_a_movement_of_duration_0(self):
        d = mtpc(button("(jump k 3)"))
        (step,) = moves(effect(d))
        assert step[3] == 0
        assert ends(d, step)["to"]["free"] == 3


HALF = "(func[real] half ((real a) (real b) (real t)) (+ a (* 0.5 t (- b a))))\n"


@rule("movement-value")
class TestThePathOfAMovement:
    """P, the path of a movement, is written in its transition (Rule mtpc-transitions)."""

    def path(self, d: dict) -> object:
        (step,) = moves(effect(d))
        return ends(d, step)["path"]

    def test_with_no_path_the_path_is_lerp(self):
        assert self.path(mtpc(button("(move k (to 1) (duration 1))"))) is None
        assert self.path(mtpc(button("(move k (to 1) (duration 1) (path lerp))"))) is None

    def test_a_declared_function(self):
        d = mtpc(button("(move k (to 1) (duration 1) (path half))", HALF))
        path = self.path(d)
        assert set(path) == {"func"}
        assert len(d["functions"][path["func"]]["params"]) == 3

    def test_a_function_written_with_fn(self):
        d = mtpc(button("(move k (to 1) (duration 1) (path (fn ((real a) (real b) (real t)) b)))"))
        assert set(self.path(d)) == {"func"}

    def test_a_declared_movement(self):
        d = mtpc(button("m", HALF + "(movement m k (to 1) (duration 1) (path half))"))
        assert set(self.path(d)) == {"func"}
