"""Two writers that meet, with the moments of their writes worked out by hand from
docs/spec/concurrency.md."""

import pytest

from ..live import live
from ._shared import act, at_once, button, fault, in_order, move, near, rule

REALS = "(real k 0) (real j 0) (point q [0 0]) (list[real] xs {0 0}) (bool t false) "
SCENE = """(motif m () (circle p) (rect u)) (scene s (circle c) (circle|none n) (exists-when n t)
  (group g (circle a) (circle e)) (line l) (m d)) (canvas v s (on-drag c c.pos)) (toggle tt t) """


def after(src: str, names: str, *acts) -> list:
    page = live(REALS + SCENE + src)
    act(page, *acts)
    return page.values(*names.split())


@rule("owners", "write-decision")
class TestOwners:
    def test_a_writer_owns_a_container_until_its_whole_effect_ends(self):
        # The movement of k ends at 1, and the effect at 3.
        src = button("x", in_order(move("k", "1"), "(wait 2)"))
        src += button("low", "(jump k 9)", "(priority 4)")
        assert after(src, "k", "x", 2.5, "low") == [1]
        assert after(src, "k", "x", 3.5, "low") == [9]

    @fault(
        "figures-11: a writer whose effect lasts 0 seconds goes on owning its containers until "
        "the next frame, so a write in between is rejected"
    )
    def test_an_effect_of_duration_0_owns_nothing_once_it_has_written(self):
        src = button("x", "(jump k 1)", "(priority 900)") + button("y", "(jump k 2)")
        assert after(src, "k", "x", "y") == [2]

    def test_an_effect_of_duration_0_owns_nothing_after_the_next_frame(self):
        src = button("x", "(jump k 1)", "(priority 900)") + button("y", "(jump k 2)")
        assert after(src, "k", "x", 0.125, "y") == [2]

    def test_a_movement_with_an_absent_target_owns_nothing(self):
        src = button("x", at_once(move("n.r", "5", 4), move("k", "4", 4)), "(priority 900)")
        page = live(REALS + SCENE + src + button("low", "(jump n.r 3)"))
        act(page, "x", 1)
        page.press("tt", "box")
        act(page, "low", 1)
        assert page.values("n.r", "k") == near([3, 2])


@rule("write-decision", "cancelled-writers")
class TestAWriteInTheMiddleOfAnEffect:
    EARLY = in_order("(wait 1)", move("k", "-5"))
    LATE = at_once(move("k", "3", 3), move("j", "3", 3))

    def test_the_writer_triggered_first_loses_when_it_writes_later(self):
        # x writes from 1 on, and y from 0.5 to 3.5. y was triggered later, so it keeps k.
        src = button("x", self.EARLY) + button("y", self.LATE)
        assert after(src, "k j", "x", 0.5, "y", 1) == near([1, 1])
        assert after(src, "k j", "x", 0.5, "y", 4) == near([3, 3])

    def test_it_writes_when_the_other_has_ended_before_its_first_write(self):
        src = button("x", self.EARLY) + button("y", move("k", "3", 0.25))
        assert after(src, "k", "x", 0.5, "y", 0.375) == near([3])
        assert after(src, "k", "x", 0.5, "y", 1.5) == near([-5])

    def test_it_cancels_the_other_with_a_higher_priority(self):
        src = button("x", self.EARLY, "(priority 501)") + button("y", self.LATE)
        k, j = after(src, "k j", "x", 0.5, "y", 3)
        # y ran for the half second before the first write of x, or for one frame less.
        assert k == near(-5)
        assert j == near(0.5, abs=0.13)

    def test_a_rejection_holds_in_the_next_rounds(self):
        effect = "(in-order (rounds 3) (jump k -9) (jump j (+ j 1)) (wait 1))"
        src = button("x", move("k", "1"), "(priority 600)") + button("y", effect)
        assert after(src, "k j", "x", 0.5, "y", 1.5) == [1, 2]
        assert after(src, "k j", "x", 0.5, "y", 1.5, "y") == [-9, 3]

    def test_the_guard_limits_the_value_before_the_decision(self):
        src = button("x", move("k", "10", 2), "(<= k 3)") + button(
            "low", "(jump k 2)", "(priority 1)"
        )
        assert after(src, "k", "x", 1, "low", 0.5) == [3]


@rule("target-containers", "write-decision")
class TestTargetsThatShareAContainer:
    """The first writer has moved for 1 of its 2 seconds when the second one starts."""

    @pytest.mark.parametrize(
        "first, second, names, values",
        [
            ("q.x (to 2)", "q.y (to 2)", "q", [[2, 1]]),
            ("q.x (to 2)", "q (to [-2 -2])", "q", [[-0.5, -1]]),
            ("q[0] (to 2)", "q.x (to -1)", "q", [[0, 0]]),
            ("xs[0] (to 2)", "xs[1] (to 2)", "xs", [[1, 1]]),
            ("c.x (to 2)", "c.pos (to [-2 -2])", "c.x c.y", [-0.5, -1]),
            ("c.shift-x (to 2)", "c.shift (to [-2 -2])", "c.shift-x c.shift-y", [-0.5, -1]),
            ("g.r (to 3)", "a.r (to 5)", "a.r e.r", [3.5, 2]),
            ("a.r (to 3)", "g.r (to 6)", "a.r e.r", [4, 4]),
            ("d.opacity (to 0)", "d.p.opacity (to 1)", "d.p.opacity d.u.opacity", [0.75, 0.5]),
            ("l.x (to 2.5)", "l.from.y (to 2)", "l.from l.to", [[2, 1], [3, 0]]),
            ("l.x (to 2.5)", "l.from.x (to -1)", "l.from l.to", [[0, 0], [2, 0]]),
            ("g.shift (to [2 2])", "a.x (to 2)", "g.shift-x a.x", [2, 1]),
        ],
    )
    def test_of_equal_priority(self, first, second, names, values):
        src = button("x", f"(move {first} (duration 2))")
        src += button("y", f"(move {second} (duration 2))")
        found = after(src, names, "x", 1, "y", 1)
        assert found == [near(v) for v in values]

    @pytest.mark.parametrize(
        "first, second, names, values",
        [
            # The first writer keeps one of the containers of the second, which moves the others.
            ("q.x (to 2)", "q (to [-2 -2])", "q", [[2, -1]]),
            ("c.x (to 2)", "c.pos (to [-2 -2])", "c.x c.y", [2, -1]),
            ("a.r (to 3)", "g.r (to 6)", "a.r e.r", [3, 4]),
            ("c.shift-y (to 2)", "c.shift (to [-2 -2])", "c.shift-x c.shift-y", [-1, 2]),
            ("d.p.opacity (to 0)", "d.opacity (to 1)", "d.p.opacity d.u.opacity", [0, 0.75]),
            ("xs[0] (to 2)", "xs[1] (to 2)", "xs", [[2, 0]]),
        ],
    )
    def test_of_a_lower_priority(self, first, second, names, values):
        src = button("x", f"(move {first} (duration 2))", "(priority 600)")
        src += button("y", f"(move {second} (duration 2))")
        found = after(src, names, "x", 1, "y", 1)
        assert found == [near(v) for v in values]


@rule("default-priorities", "cancelled-writers")
class TestAButtonDuringADrag:
    def test_a_button_pressed_during_a_drag_never_gets_what_the_drag_holds(self):
        effect = at_once(move("c.x", "9"), move("k", "9"))
        page = live(REALS + SCENE + button("x", effect))
        page.pointer("c", "down", 0, 0)
        page.pointer("c", "move", 3, 0)
        act(page, "x", 0.5)
        page.pointer("c", "up", 3, 0)
        act(page, 0.5)
        assert page.values("c.x", "k") == near([3, 9])

    def test_a_button_of_a_higher_priority_ends_the_drag(self):
        page = live(REALS + SCENE + button("x", move("c.x", "9"), "(priority 701)"))
        page.pointer("c", "down", 0, 0)
        page.pointer("c", "move", 3, 0)
        act(page, "x", 0.5)
        page.pointer("c", "move", 20, 20)
        assert page["c.x"] == near(6)
        act(page, 1)
        page.pointer("c", "move", 30, 30)
        # The drag was cancelled, so it writes no more once the button has ended.
        assert page.values("c.x", "c.y") == near([9, 0])
