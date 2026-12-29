"""What the page does by the rules on views, shapes and movements (docs/spec/lifecycle.md, scene.md,
formulas.md and concurrency.md)."""

import math

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule
SHOWS = (
    " (on-show c (at-once (move c.drawn (from 0) (to 1) (duration 1))"
    " (move c.opacity (from 0) (to 1) (duration 1))))"
)
HIDES = (
    " (on-hide c (at-once (move c.drawn (to 0) (duration 1)) (move c.opacity (to 0) (duration 1))))"
)


@rule("view-listener-signatures")
@rule("on-quiet-needs-on-live")
class TestViewListeners:
    def test_the_movement_of_each_listener_runs_when_it_is_triggered(self):
        page = live(
            "(real seen 0) (real live 0) (real quiet 0) (real ready 0) (scene s (circle c))"
            " (canvas v s (on-view (move seen (to 1) (duration 1))) (on-ready (jump ready 1))"
            " (on-live (jump live (+ live 1))) (on-quiet (jump quiet (+ quiet 1))))"
        )
        assert page.values("seen", "ready", "live", "quiet") == [0, 0, 0, 0]
        page.see("v")
        page.wait(0.5)
        assert page["seen"] == pytest.approx(0.5)
        page.wait(0.6)
        assert page.values("seen", "ready", "live", "quiet") == [1, 1, 0, 0]
        page.press("v", "switch")
        page.wait(0.1)
        assert page.values("live", "quiet") == [1, 0]
        page.press("v", "switch")
        page.wait(0.1)
        assert page.values("live", "quiet") == [1, 1]

    def test_the_source_of_an_on_show_and_of_an_on_hide(self):
        page = live(
            "(bool on false) (scene s (circle c) (circle d)) (canvas v (when on c) d"
            + SHOWS
            + HIDES
            + ")"
        )
        page.see("v")
        page.wait(0.2)
        assert (page.drawn("c"), page.drawn("d")) == (False, True)
        page["on"] = True
        page.wait(0.5)
        assert page.drawn("c")
        page.wait(1)
        page["on"] = False
        page.wait(0.5)
        # The stand-in is still on its way out, and the shape itself was never changed.
        assert page.values("c.drawn", "c.opacity") == [1, 1]
        page.wait(1)
        assert not page.drawn("c")


@rule("one-on-view")
class TestOneOnView:
    def test_one_on_view_in_each_of_two_canvases(self):
        page = live(
            "(real a 0) (real b 0) (scene s (circle c)) (canvas v s (on-view (jump a 1)))"
            " (canvas w s (on-view (jump b 1)))"
        )
        page.see("w")
        page.wait(0.1)
        assert page.values("a", "b") == [0, 1]
        page.see("v")
        page.wait(0.1)
        assert page.values("a", "b") == [1, 1]


@rule("on-view-movement")
class TestOnViewMovement:
    def test_the_canvas_is_ready_when_the_movement_ends(self):
        page = live(
            "(real k 0) (real r 0) (scene s (circle c)) (canvas v s"
            " (on-view (in-order (rounds 2) (move k (from 0) (to 1) (duration 1))))"
            " (on-ready (jump r 1)))"
        )
        page.see("v")
        page.wait(1.5)
        assert page.values("k", "r") == [pytest.approx(0.5), 0]
        page.wait(0.6)
        assert page.values("k", "r") == [1, 1]


@rule("on-view-reads-no-target")
class TestOnViewReadsNoTarget:
    def test_a_to_that_reads_another_container(self):
        page = live(
            "(real k 0) (real j 3) (real twice (* 2 j)) (scene s (circle c))"
            " (canvas v s (on-view (move k (to (+ twice 1)) (duration 0))))"
        )
        page.see("v")
        page.wait(0.1)
        assert page["k"] == 7


@rule("one-show-and-hide-per-shape")
@rule("show-and-hide-movements")
@rule("show-and-hide-targets")
class TestShowAndHide:
    def test_each_shape_has_its_own_movement(self):
        page = live(
            "(bool on false) (bool off false) (scene s (circle c) (group g (circle a) (circle b)))"
            " (canvas v (when on c) (when off g)"
            + SHOWS
            + SHOWS.replace("c.", "g.")
            .replace("on-show c", "on-show g")
            .replace("duration 1", "duration 3")
            + ")"
        )
        page.see("v")
        page.wait(0.2)
        page["on"], page["off"] = True, True
        page.wait(1.5)
        # Neither movement writes to the shape: each writes to the stand-in of its own source.
        assert page.values("c.drawn", "a.drawn", "b.opacity") == [1, 1, 1]
        assert page.drawn("c") and page.drawn("a") and page.drawn("b")


@rule("movements-at-once")
class TestMovementsAtOnce:
    def test_two_movements_one_after_the_other_write_one_container(self):
        page = live(
            "(real k 0) (button b (with-lag (move k (to 1) (duration 1))"
            " (move k (to 5) (duration 1) (lag 1))))"
        )
        page.press("b")
        found = []
        for _ in range(4):
            page.wait(0.5, step=0.5)
            found.append(page["k"])
        assert found == [0.5, 1, 3, 5]
        compile_error(
            "(real k 0) (button b (with-lag (move k (to 1) (duration 1))"
            " (move k (to 5) (duration 1) (lag 0.9))))"
        )

    def test_two_movements_together_write_two_containers(self):
        page = live(
            "(scene s (circle c)) (button b (at-once (move c.x (to 2) (duration 1))"
            " (move c.y (to 4) (duration 1))))"
        )
        page.press("b")
        page.wait(0.5, step=0.5)
        assert page.values("c.x", "c.y") == [1, 2]


@rule("shape-box")
class TestShapeBox:
    @pytest.mark.parametrize(
        ("shape", "low", "high"),
        [
            ("(circle c (pos [1 2]) (r 3) (stroke-width 40))", [-2, -1], [4, 5]),
            ("(rect c (width 4) (height 2) (rotate 90))", [-1, -2], [1, 2]),
            ("(rect c (width 2) (height 2) (rotate 45))", [-math.sqrt(2)] * 2, [math.sqrt(2)] * 2),
            ("(ellipse c (rx 3) (ry 1) (scale-x 2))", [-6, -1], [6, 1]),
            ("(line c (from [0 1]) (to [4 -1]) (head-end 'dart'))", [0, -1], [4, 1]),
            ("(triangle c (a [0 0]) (b [4 1]) (c [1 5]))", [0, 0], [4, 5]),
            ("(polyline c (points {[0 0] [2 -3] [5 1]}))", [0, -3], [5, 1]),
            ("(arc c (r 2) (from 0) (to 90))", [0, 0], [2, 2]),
            ("(ring c (r 2) (width 1) (from 0) (to 180))", [-2, 0], [2, 2]),
            ("(group c (shift [10 0]) (circle_) (circle_ (x 4)))", [9, -1], [15, 1]),
            ("(group c (scale-x 2) (circle_ (x 4)))", [6, -1], [10, 1]),
        ],
    )
    def test_the_corners_of_the_box(self, shape, low, high):
        page = live(f"(scene s {shape}) (point low (bottom-left c)) (point high (top-right c))")
        assert page["low"] == pytest.approx(low) and page["high"] == pytest.approx(high)

    def test_the_box_follows_the_shape(self):
        page = live("(scene s (circle c)) (point high (top-right c 0.5))")
        page["c.r"], page["c.x"] = 3, 10
        assert page["high"] == [13.5, 3.5]


@rule("positions")
class TestPositions:
    @pytest.mark.parametrize(
        ("shape", "at", "read", "moved"),
        [
            ("(line c (from [0 0]) (to [4 2]))", [2, 1], "c.to", [14, 2]),
            ("(triangle c (a [0 0]) (b [3 0]) (c [0 3]))", [1, 1], "c.b", [13, 0]),
            (
                "(polygon c (points {[0 0] [2 0] [4 6]}))",
                [2, 2],
                "c.points",
                [[10, 0], [12, 0], [14, 6]],
            ),
            ("(polyline c (points {}))", [0, 0], "c.points", []),
            (
                "(bezier c (from [0 0]) (to [4 0]) (controls {[2 6]}))",
                [2, 2],
                "c.controls",
                [[12, 6]],
            ),
        ],
    )
    def test_the_mean_of_the_points_and_a_write_to_it(self, shape, at, read, moved):
        page = live(f"(scene s {shape}) (real x c.x) (button b (jump c.x (+ c.x 10)))")
        assert page.values("c.x", "c.y") == at
        page.press("b")
        assert page[read] == moved
        if moved:
            assert page.values("c.x", "x", "c.y") == [at[0] + 10, at[0] + 10, at[1]]


@rule("term-box")
class TestTermBox:
    def test_the_attributes_of_the_box_of_a_term(self):
        page = live(
            "(real p 2) (formula f $'\\term{a}{x}+\\term{b}{y}'"
            " (term a (background #'red') (outline #'blue') (outline-width 3) (padding (max 0 p))"
            " (rounding 4))) (display d f (on-click f.a (jump f.b.background #'00ff00')))"
        )
        names = ("background", "outline", "outline-width", "padding", "rounding")
        assert page.values(*(f"f.a.{n}" for n in names)) == ["#ff0000ff", "#0000ffff", 3, 2, 4]
        assert page.values(*(f"f.b.{n}" for n in names)) == [None, None, 1, 0, 0]
        page["p"] = 9
        assert page["f.a.padding"] == 9


@rule("movement-duration")
class TestMovementDuration:
    """The duration of a movement that is chosen while drawing."""

    MOVES = (
        "(real k 0) (real j 0) (int i 0 (>= 0) (<= 9))"
        " (movement a k (to 1) (duration 2)) (movement b j (to 1) (duration 6)) (movement c k)"
    )

    @pytest.mark.parametrize(
        ("movement", "seconds"),
        [
            ("a", 2),
            ("b", 6),
            ("c", 0),
            ("(move k (to 1))", 0),
            ("(jump k 1)", 0),
            ("(in-order a b)", 8),
            ("(at-once a b)", 6),
            ("(with-lag a b)", 7),
            ("(with-lag (defaults (lag 0.25)) a b)", 6.5),
            ("(in-order (rounds 3) a b)", 24),
            ("(in-order (rounds none) a)", None),
            ("(in-order (defaults (duration 5)) a (move k (to 1)))", 7),
            ("(in-order a (at-once (move k (to 2)) (move j (to 2) (duration 1))))", 3),
            ("(in-order (wait 4) a)", 6),
        ],
    )
    def test_of_each_kind_of_movement(self, movement, seconds):
        page = live(
            f"{self.MOVES} (func f ((movement m)) m.duration)"
            f" (real|none t (let ((ms {{(move j (to 1) (duration 9)) {movement}}})) (f ms[i])))"
        )
        assert page["t"] == 9
        page["i"] = 1
        assert page["t"] == seconds

    def test_of_an_animation(self):
        page = live(
            f"{self.MOVES} (animation swing ((real to)) (in-order (move k (to to)) a))"
            " (real|none t (let ((ms {a (swing 3)})) ms[i].duration))"
        )
        page["i"] = 1
        assert page["t"] == 2


@rule("parameters")
@rule("members")
class TestParametersThatHoldObjects:
    def test_the_members_of_a_group(self):
        page = live(
            "(scene s (group g (circle a (x 3)) (circle b (x 5))))"
            " (func n ((group q)) q.members.length)"
            " (func xs ((group q)) (map q.members (fn ((shape m)) m.x)))"
            " (int count (n g)) (list[real] at (xs g))"
        )
        assert page.values("count", "at") == [2, [3, 5]]
        page["a.x"] = 7
        assert page["at"] == [7, 5]

    def test_a_movement_as_an_argument_of_an_animation(self):
        page = live(
            "(real k 0) (animation twice ((movement m)) (in-order m m))"
            " (button b (twice (move k (from 0) (to 1) (duration 1))))"
        )
        page.press("b")
        page.wait(0.5)
        assert page["k"] == pytest.approx(0.5)
        page.wait(1)
        assert page["k"] == pytest.approx(0.5)
        page.wait(1)
        assert page["k"] == 1
