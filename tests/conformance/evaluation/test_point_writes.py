"""Conformance tests of the rule point-writes (docs/spec/evaluation.md): a value that a writer
writes to a position is the value that an expression of the writer reads back."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ..live import live

rule = pytest.mark.rule
near = pytest.approx

SHIFTED = "(scene s (circle d (x 1) (y 2)) (group g (shift [5 0]) (circle c (x 0) (y 3)))) "
TURNED = "(scene s (group g (shift [5 0]) (rotate 90) (scale-x 2) (circle c (x 1) (y 3)))) "

number = st.integers(-8, 8).map(lambda n: n / 2)
scale = st.sampled_from([-2, -1, 0.5, 1, 3])


@st.composite
def frame(draw) -> str:
    x, y, turn = draw(number), draw(number), draw(st.sampled_from([0, 0, 30, 90, -45, 180]))
    parts = [f"(shift [{x} {y}])", f"(rotate {turn})"]
    parts += [f"(scale-x {draw(scale)})", f"(scale-y {draw(scale)})"]
    return " ".join(p for p in parts if draw(st.booleans()))


@rule("point-writes")
class TestAValueWrittenIsTheValueReadBack:
    @settings(deadline=None, max_examples=150)
    @given(outer=frame(), inner=frame(), own=frame(), x=number, y=number)
    def test_the_position_of_a_shape_in_groups(self, outer, inner, own, x, y):
        page = live(
            f"(scene s (group o {outer} (group i {inner} (circle c {own} (x 1) (y -2)))))"
            f" (button p (jump c.pos [{x} {y}])) (button bx (jump c.x {x}))"
            f" (button by (jump c.y {y}))"
            " (point w c.pos)"
        )
        before = page["w"]
        page.press("bx")
        assert page["w"] == near([x, before[1]], abs=1e-9)
        page.press("by")
        assert page["w"] == near([x, y], abs=1e-9)
        page.press("p")
        assert page["w"] == near([x, y], abs=1e-9)

    @pytest.mark.parametrize(
        ("shape", "target", "value", "read"),
        [
            ("(line l (from [0 0]) (to [2 2]))", "l.from", "[1 7]", "l.from"),
            ("(line l (from [0 0]) (to [2 2]))", "l.pos", "[1 7]", "l.pos"),
            ("(triangle l (a [0 0]) (b [2 2]) (c [0 3]))", "l.b", "[1 7]", "l.b"),
            ("(triangle l (a [0 0]) (b [2 2]) (c [0 3]))", "l.pos", "[1 7]", "l.pos"),
            ("(polyline l (points {[0 0] [2 2]}))", "l.points[1]", "[1 7]", "l.points[1]"),
            ("(polyline l (points {[0 0] [2 2]}))", "l.pos", "[1 7]", "l.pos"),
            ("(rect l (width 2) (height 1))", "l.pos", "[1 7]", "l.pos"),
            ("(text l 'a')", "l.pos", "[1 7]", "l.pos"),
            ("(m l)", "l.pos", "[1 7]", "l.pos"),
            ("(m l (x 3))", "l.p", "[1 7]", "l.p"),
            ("(m l (x 3))", "l.p", "[1 7]", "l.q.pos"),
            ("(m l (x 3))", "l.q.pos", "[1 7]", "l.q.pos"),
        ],
    )
    @pytest.mark.parametrize(
        "around", ["(shift [5 0])", "(shift [5 -1]) (rotate 30) (scale-x 2)", ""]
    )
    def test_every_container_that_places_something(self, shape, target, value, read, around):
        free = "" if ".q" in target else "(motif m ((point p [0 0])) (circle q (pos p))) "
        free = free or "(motif m () (circle q)) "
        page = live(
            f"{free}(scene s (group g {around} {shape})) (button b (move {target} (to {value})"
            f" (duration 1))) (point|none w {read})"
        )
        page.press("b")
        page.wait(1.1)
        assert page["w"] == near([1, 7], abs=1e-9)

    def test_a_list_of_points(self):
        page = live(
            "(scene s (group g (shift [5 0]) (polyline l (points {[0 0] [2 2]}))))"
            " (button b (jump l.points {[1 1] [3 3] [4 0]})) (list[point] w l.points)"
        )
        page.press("b")
        assert page.values("w", "l.points") == [
            [[1, 1], [3, 3], [4, 0]],
            [[-4, 1], [-2, 3], [-1, 0]],
        ]

    def test_one_coordinate_of_an_end(self):
        page = live(
            "(scene s (group g (shift [5 0]) (line l (from [0 0]) (to [2 2]))))"
            " (button b (jump l.from.x 0)) (point v l.from) (point w l.to)"
        )
        page.press("b")
        assert page.values("v", "w") == [[0, 0], [7, 2]]

    def test_each_member_of_a_spread(self):
        page = live(
            "(scene s (group g (circle a) (group h (shift [5 0]) (circle c (x 1)))))"
            " (button b (jump g.x 2)) (real v a.x) (real w c.x)"
        )
        page.press("b")
        assert page.values("v", "w", "c.x") == [2, 2, -3]


@rule("point-writes")
class TestWhatTheRuleAdds:
    def test_a_shape_lands_on_a_shape_outside_its_group(self):
        page = live(SHIFTED + "(button b (jump c.pos d.pos)) (point w c.pos)")
        page.press("b")
        assert page.values("w", "c.x", "c.y") == [[1, 2], -4, 2]

    def test_a_turned_frame_changes_both_stored_numbers(self):
        page = live(TURNED + "(button b (jump c.x 1)) (point w c.pos)")
        assert page["w"] == near([2, 2])
        page.press("b")
        assert page["w"] == near([1, 2])
        assert page.values("c.x", "c.y") == near([1, 4])

    def test_two_coordinates_at_once_in_a_turned_frame(self):
        page = live(
            TURNED
            + "(button b (at-once (move c.x (to 1) (duration 1)) (move c.y (to 7) (duration 1))))"
            " (point w c.pos)"
        )
        page.press("b")
        page.wait(0.5, step=0.1)
        assert page["w"] == near([1.5, 4.5])
        page.wait(0.6, step=0.1)
        assert page["w"] == near([1, 7])

    @pytest.mark.parametrize("step", [0.05, 0.3, 1.0])
    @pytest.mark.parametrize("order", [(0, 1), (1, 0)])
    def test_the_frames_are_those_at_the_start_of_the_movement(self, order, step):
        both = ["(move c.x (to 1) (duration 1))", "(move g.shift-x (to 0) (duration 1))"]
        page = live(
            SHIFTED + f"(button b (at-once {both[order[0]]} {both[order[1]]})) (real w c.x)"
        )
        page.press("b")
        page.wait(1.1, step=step)
        assert page.values("c.x", "w") == near([-4, -4])

    def test_a_later_movement_starts_with_the_frames_of_then(self):
        page = live(SHIFTED + "(button b (in-order (jump g.shift-x 3) (jump c.x 1))) (real w c.x)")
        page.press("b")
        assert page.values("w", "c.x") == [1, -2]

    def test_a_path_is_in_the_coordinates_of_the_writer(self):
        page = live(
            SHIFTED + "(real at 0) (button b (move c.pos (to [1 3]) (duration 1)"
            " (path (fn (a z u) (if (< u 1) [(. a 0) (+ (. a 1) u)] z))))) (point w c.pos)"
        )
        page.press("b")
        page.wait(0.5, step=0.1)
        assert page["w"] == near([5, 3.5])
        page.wait(0.6, step=0.1)
        assert page["w"] == near([1, 3])

    def test_a_guard_is_in_the_coordinates_of_the_writer(self):
        page = live(SHIFTED + "(button b (jump c.x 4) (<= c.x 2)) (real w c.x)")
        page.press("b")
        assert page.values("w", "c.x") == [2, -3]

    def test_a_movement_with_no_to_moves_nothing(self):
        page = live(SHIFTED + "(button b (move c.x (duration 1))) (real w c.x)")
        page.press("b")
        page.wait(1.1)
        assert page["w"] == near(5)

    def test_a_member_of_a_row_keeps_its_place(self):
        page = live(
            "(scene s (row g (shift [5 0]) (circle a (r 1)) (circle c (r 1))))"
            " (button b (move c.x (to 1) (duration 1))) (real w c.x)"
        )
        assert page["w"] == 7
        page.press("b")
        page.wait(1.1)
        # The shift of the row is undone, and the row gives c its place again.
        assert page.values("c.x", "w") == near([-4, 7])

    def test_a_write_in_a_fixed_size_group_is_in_pixels(self):
        page = live(
            "(scene s (group g (fixed-size true) (shift [5 0]) (circle c (x 3))))"
            " (button b (jump c.x 1))"
        )
        page.press("b")
        assert page["c.x"] == 1

    def test_a_scale_of_0_changes_nothing(self):
        page = live("(scene s (group g (scale-x 0) (circle c (x 3)))) (button b (jump c.x 1))")
        page.press("b")
        assert page["c.x"] == 3

    @pytest.mark.parametrize(
        ("target", "read"),
        [
            ("g.shift", "g.shift-x"),
            ("g.shift-x", "g.shift-x"),
            ("c.r", "c.r"),
            ("g.rotate", "g.rotate"),
        ],
    )
    def test_no_other_write_is_converted(self, target, read):
        to = "[2 0]" if target == "g.shift" else "2"
        page = live(
            "(scene s (group o (shift [5 0]) (scale-x 3) (group g (shift [1 1]) (circle c (r 1)))))"
            f" (button b (jump {target} {to}))"
        )
        page.press("b")
        assert page[read] == 2

    def test_a_top_level_variable_is_not_converted(self):
        page = live(SHIFTED + "(point p [0 0]) (button b (jump p c.pos))")
        page.press("b")
        assert page["p"] == [5, 3]


@rule("point-writes", "step-states")
class TestStates:
    PLAY = (
        "(play p (in-order (move c.x (to 1) (duration 1)) (move g.shift-x (to 0) (duration 1))))"
        " (real w c.x)"
    )

    def test_a_group_that_moves_after_its_member(self):
        page = live(SHIFTED + self.PLAY)
        page.press("p")
        page.wait(2.1)
        # c has moved with the group since step 1.
        assert page["w"] == near(-4)
        assert page["p.step"] == 2

    def test_a_point_and_one_coordinate(self):
        page = live(
            TURNED + "(play p (in-order (move c.pos (to [1 1]) (duration 1))"
            " (move g.rotate (to 0) (duration 1)) (move c.x (to 5) (duration 1)))) (real w c.x)"
        )
        page.press("p")
        page.wait(3.1)
        assert page["w"] == near(5)
        assert page["p.step"] == 3
