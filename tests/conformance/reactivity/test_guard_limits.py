"""Conformance tests of the rule guard-limits (docs/spec/reactivity.md).

How the runtime brings a written number into each guard is checked with the runtime. The compiler
writes each guard of a writer into its "conditions", with its operator, its container and a limit
that the runtime evaluates at each write."""

from ._shared import SCENE, canvas, listener, mtpc, obj, pytest, rule


def clamps(d: dict, found: dict) -> list:
    return [
        (d["objects"][c["target"][0]]["name"], c["target"][1], c["op"]) for c in found["conditions"]
    ]


@rule("guard-limits")
class TestGuardLimits:
    def test_a_guard_on_the_x_of_a_drag_of_pos(self):
        d = mtpc(canvas("(on-drag c c.pos (<= c.x 5))"))
        found = listener(d, "on-drag")
        assert clamps(d, found) == [("c", "x", "<=")]
        assert found["conditions"][0]["limit"]["free"] == 5

    @pytest.mark.parametrize("op", ["<", "<=", ">", ">="])
    def test_each_operator(self, op):
        d = mtpc(canvas(f"(on-click c (move k (to 1) (duration 1)) ({op} k 5))"))
        assert clamps(d, listener(d, "on-click")) == [("k", None, op)]

    def test_the_limit_is_evaluated_at_each_write(self):
        d = mtpc(canvas("(on-drag c c.pos (<= c.x j))"))
        limit = listener(d, "on-drag")["conditions"][0]["limit"]
        assert "bound" in limit
        assert limit["deps"] == [[d["names"]["j"], None]]

    def test_every_guard_of_a_writer(self):
        d = mtpc(canvas("(on-drag c c.pos (<= c.x 5) (>= c.y 0))"))
        assert clamps(d, listener(d, "on-drag")) == [("c", "x", "<="), ("c", "y", ">=")]

    def test_a_guard_of_a_control(self):
        d = mtpc(SCENE + "(button b (move k (to 1) (duration 2)) (<= k 0.5))")
        assert clamps(d, obj(d, "b")) == [("k", None, "<=")]

    @pytest.mark.parametrize("over, limits", [("2", [0, 1]), ("(range 1 3)", [1, 2])])
    @pytest.mark.parametrize(
        "written", ["(button b (move k (to 1)) {})", "(slider b k (from 0) (to 1) {})"]
    )
    def test_the_guards_that_a_foreach_makes(self, written, over, limits):
        d = mtpc(SCENE + written.format(f"(foreach i {over} (>= k i))"))
        assert [c["limit"]["free"] for c in obj(d, "b")["conditions"]] == limits

    def test_the_guards_that_a_foreach_makes_in_a_listener(self):
        d = mtpc(canvas("(on-click c (move k (to 1)) (foreach i 2 (>= k (* 3 i))))"))
        assert [c["limit"]["free"] for c in listener(d, "on-click")["conditions"]] == [0, 3]

    def test_the_guards_that_a_foreach_makes_in_each_copy_of_a_writer(self):
        d = mtpc(
            SCENE + "(foreach n 2 (button @'b-{n}' (move k (to 1))"
            " (foreach i 2 (>= k (+ i (* 10 n))))))"
        )
        for n in range(2):
            found = obj(d, f"b-{n}")["conditions"]
            assert [c["limit"]["free"] for c in found] == [10 * n, 10 * n + 1]

    def test_the_guards_that_a_foreach_makes_over_a_list_known_only_while_drawing(self):
        src = (
            "((list[real] (length 2)) js {1 2}) (button b (move k (to 1)) (foreach i js (>= k i)))"
        )
        d = mtpc(SCENE + src)
        found = [c["limit"] for c in obj(d, "b")["conditions"]]
        assert [c["deps"] for c in found] == [[[d["names"]["js"], None]]] * 2
