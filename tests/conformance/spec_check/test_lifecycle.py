"""Sources that the rules of docs/spec/lifecycle.md refuse or allow, and what the page then does."""

import pytest

from mathterpiece.errors import CompileError

from ..live import live
from ..support import accepted, compile_error
from ._shared import at_once, fault, near, rule


def fade(*shapes: str, more: str = "") -> str:
    """A movement that writes to the drawn and the opacity of each shape."""
    moves = [
        f"(move {s}.{a} (from 0) (to 1) (duration 1))" for s in shapes for a in ("drawn", "opacity")
    ]
    return at_once(*moves, more)


def canvas(shapes: str, listeners: str) -> str:
    motif = "(motif m () (circle p (r 1)) (rect u (width 1)))"
    return f"(real k 0) (real j 0) {motif} (scene s {shapes}) (canvas v s {listeners})"


def allowed(src: str) -> None:
    try:
        accepted(src)
    except CompileError as error:
        pytest.fail(str(error))


@rule("on-view-reads-no-target")
class TestOnViewReadsNoTarget:
    SHAPES = """(circle a (r 1)) (group g (circle e (r 1))) (line l (from [0 0]))
      (triangle t (a [0 0]))"""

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

    @fault(
        "figures-19: a to that reads the same container through another target compiles: a spread "
        "and a member, or the x of a line and one of its ends"
    )
    @pytest.mark.parametrize(
        "target, to",
        [
            ("g.opacity", "e.opacity"),
            ("e.opacity", "g.opacity[0]"),
            ("l.x", "l.from.x"),
            ("l.pos", "l.from"),
            ("l.from", "l.pos"),
            ("t.y", "t.a.y"),
        ],
    )
    def test_a_target_that_stands_for_other_containers(self, target, to):
        view = f"(on-view (move {target} (to {to}) (duration 1)))"
        compile_error(canvas(self.SHAPES, view))

    def test_a_to_that_reads_the_target_of_another_movement(self):
        page = live(canvas(self.SHAPES, f"(on-view {at_once('(jump k a.r)', '(jump a.r 5)')})"))
        page.see("v")
        page.wait(0.1)
        assert page.values("k", "a.r") == [1, 5]


COPIES = "figures-20: the copies that a foreach makes in the body of a canvas are not checked: "


@rule("one-on-view", "one-show-and-hide-per-shape", "on-quiet-needs-on-live")
class TestListenersInAForeach:
    @fault(COPIES + "two on-view compile, and the second one cancels the first")
    def test_two_copies_of_an_on_view(self):
        compile_error(canvas("(circle a)", "(foreach i 2 (on-view (jump k i)))"))

    def test_one_copy_and_one_beside_it(self):
        two = "(foreach i 1 (on-view (jump k i))) (on-view (jump j 1))"
        compile_error(canvas("(circle a)", two))

    @fault(COPIES + "two on-show of one shape compile")
    def test_two_copies_of_an_on_show(self):
        compile_error(canvas("(circle a (r 1))", f"(foreach i 2 (on-show a {fade('a')}))"))

    @fault(COPIES + "an on-quiet in a canvas with no on-live compiles")
    def test_an_on_quiet_and_no_on_live(self):
        compile_error(canvas("(circle a)", "(foreach i 1 (on-quiet (jump k 1)))"))


@rule("one-show-and-hide-per-shape")
class TestOneShapeWithTwoNames:
    @fault("figures-21: two on-show of one shape compile when one names it through its group")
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

    @fault(
        "figures-22: the shapes that a shape declared with a motif holds, and such a shape in a "
        "group, are not counted among the shapes that the source holds"
    )
    @pytest.mark.parametrize(
        "source, movement",
        [
            ("d", fade("d.p", "d.u")),
            ("d", fade("d", more="(move d.p.x (from 0) (duration 1))")),
            ("g", fade("d", "a")),
            ("g", fade("g", more="(move d.x (from 0) (duration 1))")),
        ],
    )
    def test_the_shapes_that_a_motif_holds(self, source, movement):
        allowed(canvas("(group g (m d (x 1)) (circle a (r 1)))", f"(on-show {source} {movement})"))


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
