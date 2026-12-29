"""Conformance tests of the rule movement-value (docs/spec/time.md).

What a movement writes at each instant is checked with the runtime. The compiler writes into the
.mtpc the duration of each movement and an expression for its to, which the runtime reads when the
movement starts."""

from ._shared import button, effect, moves, mtpc, rule, target


@rule("movement-value")
class TestMovementValue:
    def test_the_duration_and_the_to(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert target(d, step) == ("k", None)
        assert step["duration"] == 2
        assert step["to"][2] == 1

    def test_x0_is_the_value_of_the_target_when_the_movement_starts(self):
        d = mtpc(button("(move k (to 1) (duration 2))"))
        (step,) = moves(effect(d))
        assert "from" not in step

    def test_x1_is_read_when_the_movement_starts(self):
        d = mtpc(button("(move k (to j) (duration 2))"))
        (step,) = moves(effect(d))
        assert step["to"] == ["read", "real", d["names"]["j"], None]

    def test_a_jump_is_a_movement_of_duration_0(self):
        d = mtpc(button("(jump k 3)"))
        (step,) = moves(effect(d))
        assert step["duration"] == 0
        assert step["to"][2] == 3


HALF = "(func[real] half ((real a) (real b) (real t)) (+ a (* 0.5 t (- b a))))\n"


@rule("movement-value")
class TestThePathOfAMovement:
    """P, the path of a movement, is written in its transition (Rule mtpc-transitions)."""

    def path(self, d: dict) -> object:
        (step,) = moves(d)
        return step["path"]

    def test_with_no_path_the_path_is_lerp(self):
        assert self.path(mtpc(button("(move k (to 1) (duration 1))"))) is None
        given = self.path(mtpc(button("(move k (to 1) (duration 1) (path lerp))")))
        # A built-in function that is a value is written by its name (Rule mtpc-expressions).
        assert (given[0], given[2]) == ("function", "lerp")

    def test_a_declared_function(self):
        d = mtpc(button("(move k (to 1) (duration 1) (path half))", HALF))
        path = self.path(d)
        assert path[0] == "function"
        assert len(d["functions"][path[2]]["params"]) == 3

    def test_a_function_written_with_fn(self):
        d = mtpc(button("(move k (to 1) (duration 1) (path (fn ((real a) (real b) (real t)) b)))"))
        assert self.path(d)[0] in ("fn", "function")

    def test_a_declared_movement(self):
        d = mtpc(button("m", HALF + "(movement m k (to 1) (duration 1) (path half))"))
        assert self.path(d)[0] in ("fn", "function")
