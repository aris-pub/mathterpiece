"""Sources that the rules of docs/spec/lifecycle.md refuse or allow, and what the page then does."""

import pytest

from ..live import live
from ..support import accepted, compile_error
from ._shared import at_once, near, rule


def fade(*shapes: str, more: str = "") -> str:
    """A movement that writes to the drawn and the opacity of each shape."""
    moves = [
        f"(move {s}.{a} (from 0) (to 1) (duration 1))" for s in shapes for a in ("drawn", "opacity")
    ]
    return at_once(*moves, more)


def canvas(shapes: str, listeners: str) -> str:
    motif = "(motif m () (circle p (r 1)) (rect u (width 1)))"
    return f"(real k 0) (real j 0) {motif} (scene s {shapes}) (canvas v s {listeners})"


@rule("on-view-reads-no-target")
class TestOnViewReadsNoTarget:
    SHAPES = """(circle a (r 1)) (group g (circle e (r 1))) (group w (m d (x 1)))
      (line l (from [0 0])) (triangle t (a [0 0])) (real a2 (* 2 e.x))"""

    @pytest.mark.parametrize(
        "target, to",
        [
            ("a.pos", "[a.y 1]"),
            ("a.x", "a.pos.x"),
            ("a.shift", "[a.shift-x 1]"),
        ],
    )
    def test_a_point_and_its_coordinate(self, target, to):
        view = f"(on-view (move {target} (to {to}) (duration 1)))"
        compile_error(canvas(self.SHAPES, view))

    @pytest.mark.parametrize(
        "target, to",
        [
            ("g.opacity", "e.opacity"),
            ("e.opacity", "g.opacity[0]"),
            ("l.x", "l.from.x"),
            ("l.pos", "l.from"),
            ("l.from", "l.pos"),
            ("t.y", "t.a.y"),
            ("d.opacity", "d.p.opacity"),
            ("d.p.opacity", "w.opacity[0][0]"),
            ("g.x", "a2"),
        ],
    )
    def test_a_target_that_stands_for_other_containers(self, target, to):
        view = f"(on-view (move {target} (to {to}) (duration 1)))"
        compile_error(canvas(self.SHAPES, view))

    @pytest.mark.parametrize(
        "target, to",
        [
            ("l.x", "l.from.y"),
            ("l.from", "l.to"),
            ("a.x", "a.y"),
            ("d.p.opacity", "d.u.opacity"),
            ("g.opacity", "a.opacity"),
        ],
    )
    def test_a_to_that_reads_another_container(self, target, to):
        view = f"(on-view (move {target} (to {to}) (duration 1)))"
        accepted(canvas(self.SHAPES, view))

    def test_a_to_that_reads_the_target_of_another_movement(self):
        page = live(canvas(self.SHAPES, f"(on-view {at_once('(jump k a.r)', '(jump a.r 5)')})"))
        page.see("v")
        page.wait(0.1)
        assert page.values("k", "a.r") == [1, 5]


@rule("one-on-view", "one-show-and-hide-per-shape", "on-quiet-needs-on-live")
class TestListenersInAForeach:
    def test_two_copies_of_an_on_view(self):
        compile_error(canvas("(circle a)", "(foreach i 2 (on-view (jump k i)))"))

    def test_one_copy_and_one_beside_it(self):
        two = "(foreach i 1 (on-view (jump k i))) (on-view (jump j 1))"
        compile_error(canvas("(circle a)", two))

    def test_two_copies_of_an_on_show(self):
        compile_error(canvas("(circle a (r 1))", f"(foreach i 2 (on-show a {fade('a')}))"))

    def test_an_on_quiet_and_no_on_live(self):
        compile_error(canvas("(circle a)", "(foreach i 1 (on-quiet (jump k 1)))"))


CLICKED = """(group g (circle b) (circle e)) (group dots (foreach i 3 (circle_ (x i))))
  (group named (foreach i 3 (circle @'c-{i}' (x i)))) (m d (x 1)) (m w (x 2))"""


@rule("listener-signatures")
class TestOneOnClickForAShape:
    @pytest.mark.parametrize(
        "listeners",
        [
            "(foreach s {b b} (on-click s J))",
            "(on-click b J) (foreach s g.members (on-click s J))",
            "(foreach i 3 (on-click dots[0] J))",
            "(on-click dots[1] J) (on-click dots[-2] J)",
            "(on-click dots[1] J) (foreach i 3 (on-click dots[i] J))",
            "(on-click dots[1] J) (foreach s dots.members (on-click s J))",
            "(foreach i 3 (on-click @'c-{i}' J)) (on-click c-1 J)",
            "(foreach i 3 (on-click @'c-{i}' J)) (on-click named[2] J)",
            "(on-click d.p J) (on-click d.p J)",
            "(let ((q b)) (on-click q J)) (on-click b J)",
        ],
    )
    def test_two_listeners_with_one_source(self, listeners):
        compile_error(canvas(CLICKED, listeners.replace("J", "(jump k 1)")))

    @pytest.mark.parametrize(
        "listeners",
        [
            "(foreach s dots.members (on-click s J))",
            "(foreach i 3 (on-click dots[i] J)) (on-click g[0] J)",
            "(foreach i 3 (on-click @'c-{i}' J)) (on-click b J)",
            "(on-click d.p J) (on-click w.p J) (on-click d J)",
            "(foreach i 0 (on-click b J) (on-click b J))",
        ],
    )
    def test_listeners_with_a_source_each(self, listeners):
        accepted(canvas(CLICKED, listeners.replace("J", "(jump k 1)")))


@rule("one-show-and-hide-per-shape")
class TestOneShapeWithTwoNames:
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    @pytest.mark.parametrize("first, second", [("a", "g.a"), ("a", "g[0]"), ("g.a", "g.a")])
    def test_two_listeners(self, kind, first, second):
        listeners = " ".join(f"({kind} {source} {fade('a')})" for source in (first, second))
        compile_error(canvas("(group g (circle a (r 1)))", listeners))


@rule("show-and-hide-movements", "show-and-hide-targets")
class TestShowAndHideMovements:
    GROUPS = "(group g (group h (circle a (r 1))) (circle b (r 1)))"

    def test_a_group_in_a_group(self):
        accepted(canvas(self.GROUPS, f"(on-show g {fade('h', 'b')})"))
        compile_error(canvas(self.GROUPS, f"(on-show g {fade('h')})"))
        compile_error(canvas(self.GROUPS, f"(on-show h {fade('g')})"))

    def test_a_shape_declared_with_a_motif(self):
        accepted(canvas("(m d (x 1))", f"(on-show d {fade('d')})"))
        compile_error(canvas("(m d (x 1))", f"(on-show d {fade('d.p')})"))

    @pytest.mark.parametrize(
        "source, movement",
        [
            ("d", fade("d.p", "d.u")),
            ("d", fade("d", more="(move d.p.x (from 0) (to d.p.x) (duration 1))")),
            ("g", fade("d", "a")),
            ("g", fade("g", more="(move d.x (from 0) (to d.x) (duration 1))")),
        ],
    )
    def test_the_shapes_that_a_motif_holds(self, source, movement):
        accepted(canvas("(group g (m d (x 1)) (circle a (r 1)))", f"(on-show {source} {movement})"))

    def test_a_motif_in_a_motif_and_a_group_in_a_motif(self):
        src = "(motif n () (m i) (group h (circle q)) (square v)) (scene s (n d) (n w)) "
        src = "(motif m () (circle p) (rect u)) (variant square () (rect_ (width 2))) " + src
        src += "(canvas c s (on-show d {}))"
        accepted(src.format(fade("d")))
        accepted(src.format(fade("d.i", "d.h", "d.v")))
        accepted(src.format(fade("d.i.p", "d.i.u", "d.h.q", "d.v")))
        compile_error(src.format(fade("d.i.p", "d.h", "d.v")))
        compile_error(src.format(fade("d.i", "d.h")))
        compile_error(src.format(fade("d", "w.i")))

    def test_the_copies_of_a_foreach(self):
        shapes = "(group g (foreach i 3 (circle @'c-{i}' (x i)))) (circle a)"
        accepted(canvas(shapes, f"(on-show g {fade('g')})"))
        accepted(canvas(shapes, f"(on-show g {fade('c-0', 'c-1', 'c-2')})"))
        compile_error(canvas(shapes, f"(on-show g {fade('c-0', 'c-1')})"))
        accepted(canvas(shapes, f"(foreach i 3 (on-show g[i] {fade('g[i]')}))"))


@rule("canvas-ready", "on-view-trigger", "on-ready-trigger")
class TestOnView:
    def test_a_writer_of_the_priority_1000_ends_the_on_view(self):
        src = canvas(
            "(circle a)",
            "(on-view (at-once (move k (to 1) (duration 2)) (move z (to 1) (duration 2))))"
            " (on-ready (jump j (+ j 1)))",
        )
        page = live(
            "(real z 0) "
            + src
            + "(button low (jump k 9) (priority 999)) (button high (jump k 8) (priority 1000))"
        )
        page.see("v")
        page.wait(1, 0.25)
        page.press("low")
        assert page.values("k", "j") == near([0.5, 0])
        page.press("high")
        page.wait(1, 0.25)
        # The canvas is ready at once, and the other movement of the on-view has ended too.
        assert page.values("k", "z", "j") == near([8, 0.5, 1])

    def test_a_container_that_left_its_first_value_and_came_back(self):
        page = live(canvas("(circle a)", "(on-view (move k (to 4) (duration 1)))"))
        page["k"] = 2
        page["k"] = 0
        page.see("v")
        page.wait(0.5, 0.25)
        assert page["k"] == near(2)

    def test_an_on_ready_reads_what_a_jump_of_the_on_view_wrote(self):
        page = live(canvas("(circle a)", "(on-view (jump k 4)) (on-ready (jump j (+ j k)))"))
        page.see("v")
        page.wait(0.1)
        assert page.values("k", "j") == [4, 4]
