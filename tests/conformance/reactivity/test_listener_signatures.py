"""Conformance tests of the rule listener-signatures (docs/spec/reactivity.md)."""

from mtpc_check import errors

from ..support import raw_mtpc
from ._shared import (
    MOVE,
    SCENE,
    STOP_PROPAGATION,
    accepted,
    canvas,
    compile_error,
    display,
    mtpc,
    pytest,
    rejected,
    rule,
)

DRAG = "(on-drag c (as p) (move c.pos (to p) (duration 0)))"
POINTERMOVE = "(on-pointermove c (as p) (move q (to p) (duration 0)))"


@rule("listener-signatures")
class TestListenerSignatures:
    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_listener_on_a_shape(self, kind):
        accepted(canvas(f"({kind} c {MOVE})"))
        accepted(canvas(f"({kind} g {MOVE})"))

    def test_an_on_drag_and_an_on_pointermove_on_a_shape(self):
        accepted(canvas(DRAG))
        accepted(canvas(POINTERMOVE))

    def test_an_on_pointermove_with_no_source(self):
        accepted(canvas("(on-pointermove (as p) (move q (to p) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-click", "on-enter", "on-leave"])
    def test_a_listener_on_a_term(self, kind):
        accepted(display(f"({kind} f.t {MOVE})"))

    def test_an_on_drag_on_a_term(self):
        compile_error(display("(on-drag f.t (as p) (move k (to p.x) (duration 0)))"))

    @pytest.mark.parametrize("kind", ["on-release", "on-dragstart", "on-dragend"])
    def test_a_listener_that_takes_no_term(self, kind):
        compile_error(display(f"({kind} f.t {MOVE})"))

    def test_an_on_pointermove_on_a_term(self):
        rejected(display("(on-pointermove f.t (as p) (move k (to p.x) (duration 0)))"))

    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_source_that_is_not_a_shape(self, kind):
        compile_error(canvas(f"({kind} k {MOVE})"))

    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_a_listener_needs_a_movement(self, kind):
        accepted(canvas(f"({kind} c {MOVE})"))
        compile_error(canvas(f"({kind} c)"))
        compile_error(canvas(f"({kind} c (active true))"))

    def test_the_movement_of_an_on_drag_is_an_instant(self):
        accepted(canvas(DRAG))
        compile_error(canvas("(on-drag c (as p) (move c.pos (to p) (duration 1)))"))

    def test_a_movement_group_of_duration_0_is_an_instant(self):
        accepted(
            canvas(
                "(on-drag c (as p) (at-once (move c.x (to p.x) (duration 0))"
                " (move k (to p.y) (duration 0))))"
            )
        )
        compile_error(
            canvas("(on-drag c (as p) (in-order (move c.x (to p.x) (duration 0)) (wait 1)))")
        )

    def test_the_movement_of_an_on_pointermove_is_an_instant(self):
        accepted(canvas(POINTERMOVE))
        compile_error(canvas("(on-pointermove c (as p) (move q (to p) (duration 1)))"))

    @pytest.mark.parametrize(
        "kind", ["on-click", "on-release", "on-dragstart", "on-dragend", "on-enter", "on-leave"]
    )
    def test_any_other_listener_takes_any_movement(self, kind):
        accepted(canvas(f"({kind} c (in-order {MOVE} (wait 1) (move j (to 1) (duration 2))))"))

    @pytest.mark.parametrize("kind", STOP_PROPAGATION)
    def test_stop_propagation(self, kind):
        accepted(canvas(f"({kind} c {MOVE} (stop-propagation true))"))

    @pytest.mark.parametrize("kind", STOP_PROPAGATION)
    @pytest.mark.parametrize("values", ["", " true true"])
    def test_stop_propagation_holds_one_value(self, kind, values):
        compile_error(canvas(f"({kind} c {MOVE} (stop-propagation{values}))"))

    def test_stop_propagation_on_an_on_pointermove(self):
        accepted(
            canvas("(on-pointermove c (as p) (move q (to p) (duration 0)) (stop-propagation true))")
        )

    @pytest.mark.parametrize("kind", ["on-enter", "on-leave"])
    def test_no_stop_propagation_on_an_on_enter_and_an_on_leave(self, kind):
        compile_error(canvas(f"({kind} c {MOVE} (stop-propagation true))"))

    def test_no_stop_propagation_on_an_on_drag(self):
        compile_error(canvas("(on-drag c c.pos (stop-propagation true))"))


TWO = (
    "(scene s (group g (circle a (r 1)) (circle b (r 1)))) (real x 0) (bool on true)"
    " (int n 0 (>= 0) (<= 1)) (int c const@1) (int m (- 1 n)) "
)
KINDS = [
    "on-click",
    "on-release",
    "on-dragstart",
    "on-dragend",
    "on-enter",
    "on-leave",
    "on-drag",
    "on-pointermove",
]


@rule("listener-signatures")
class TestTheSourceIsKnownWhenCompiling:
    @pytest.mark.parametrize("kind", KINDS)
    @pytest.mark.parametrize("source", ["g[n]", "g[m]", "(if on a b)", "(. g (if on 'a' 'b'))"])
    def test_a_source_known_only_while_drawing_is_an_error(self, kind, source):
        compile_error(TWO + f"(canvas v s ({kind} {source} (move x (to 1))))")

    @pytest.mark.parametrize("kind", KINDS)
    @pytest.mark.parametrize("source", ["a", "g.a", "g[0]", "g[-1]", "g[c]", "g", "g.members[1]"])
    def test_a_source_known_when_compiling(self, kind, source):
        accepted(TWO + f"(canvas v s ({kind} {source} (move x (to 1))))")

    def test_a_source_chosen_by_the_name_of_a_foreach(self):
        accepted(TWO + "(canvas v s (foreach i 2 (on-click g[i] (move x (to i)))))")
        accepted(TWO + "(canvas v s (foreach p g.members (on-click p (move x (to p.r)))))")

    def test_a_let_name(self):
        accepted(TWO + "(canvas v s (let ((p g[c])) (on-click p (move x (to 1)))))")
        compile_error(TWO + "(canvas v s (let ((p g[n])) (on-click p (move x (to 1)))))")

    @pytest.mark.parametrize("kind", KINDS)
    def test_an_or_whose_first_shape_may_be_none(self, kind):
        # Whether a exists is known only while drawing, so the or? chooses its shape then.
        src = (
            "(real x 0) (bool on true)"
            " (scene s (circle|none a (r 1)) (exists-when a on) (circle b (r 1)))"
        )
        compile_error(src + f" (canvas v s ({kind} (or? a b) (move x (to 1))))")
        accepted(src + f" (canvas v s ({kind} a (move x (to 1))))")

    def test_a_copy_that_may_be_none_is_known(self):
        accepted(
            "(int n 3 (>= 0) (<= 5)) (real x 0)"
            " (scene s (foreach k n (circle @'c-{k}' (r 1))))"
            " (canvas v s (on-click c-4 (move x (to 1))))"
        )

    @pytest.mark.parametrize("kind", KINDS)
    @pytest.mark.parametrize(
        "source",
        [
            "(if (= c 1) a b)",
            "(when true a)",
            "(cond ((= c 1) a) (else b))",
            "(or? (when (= c 1) a) b)",
        ],
    )
    def test_an_if_known_when_compiling(self, kind, source):
        listener = next(
            o
            for o in mtpc(TWO + f"(canvas v s ({kind} {source} (move x (to 1)) (<= x 2)))")[
                "objects"
            ]
            if o["kind"] == kind
        )
        assert listener["shape"] == 2
        assert len(listener["conditions"]) == 1

    @pytest.mark.parametrize("guard", ["(if true (<= x 2) (<= x 3))", "(and (<= x 2) (>= x 0))"])
    def test_an_if_after_the_source_is_not_a_guard(self, guard):
        compile_error(TWO + f"(canvas v s (on-click a (move x (to 1)) {guard}))")
        compile_error(TWO + f"(canvas v s (on-click (if true a b) (move x (to 1)) {guard}))")
        compile_error(TWO + "(canvas v s (on-click a (move x (to 1)) (if true a b)))")

    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_an_if_as_the_source_of_an_on_show(self, kind):
        shown = "(at-once (move b.drawn (to 1)) (move b.opacity (to 1)))"
        source = TWO + f"(canvas v s ({kind} (if (= c 1) b a) MOVE))"
        accepted(source.replace("MOVE", shown))
        compile_error(source.replace("MOVE", "(move b.r (to 1))"))
        compile_error(source.replace("MOVE", shown.replace("b.", "a.")))


GROUP = "(at-once (move k (to p.x)) (move j (to p.y)))"


@rule("listener-signatures")
@rule("mtpc-listener-entries")
class TestTheMovementOfAGestureIsAnyInstant:
    """The movement of an on-drag or an on-pointermove may be any instant, such as a group of
    moves, and the .mtpc holds it as an animation when it is not one move."""

    @pytest.mark.parametrize(
        "written", [f"(on-drag c (as p) {GROUP})", f"(on-pointermove c (as p) {GROUP})"]
    )
    def test_a_group_of_two_moves_is_an_animation(self, written):
        d = mtpc(canvas(written))
        (found,) = [o for o in d["objects"] if o["kind"] == written[1:].split()[0]]
        assert "target" not in found and "map" not in found
        steps = d["objects"][found["animation"]]["steps"]
        assert steps[0] == "at-once"
        assert [s[1] for s in steps[1:]] == [
            [d["names"]["k"], None],
            [d["names"]["j"], None],
        ]
        assert errors(raw_mtpc(canvas(written))) == []

    def test_a_use_of_an_animation_of_two_moves_is_an_animation(self):
        src = (
            SCENE
            + "(animation put ((point at)) (at-once (move k (to at.x)) (move j (to at.y))))"
            + " (canvas v s (on-drag c (as p) (put p)))"
        )
        d = mtpc(src)
        (found,) = [o for o in d["objects"] if o["kind"] == "on-drag"]
        assert "target" not in found
        assert d["objects"][found["animation"]]["steps"][0] == "at-once"

    def test_one_move_keeps_its_target_and_its_map(self):
        d = mtpc(canvas("(on-drag c (as p) (move c.pos (to p)))"))
        (found,) = [o for o in d["objects"] if o["kind"] == "on-drag"]
        assert found["target"] == [d["names"]["c"], "pos"]
        assert "map" in found and "animation" not in found


CHOICE = "(if (> p.x 0) (move k (to p.x) (duration 0)) (move j (to p.y) (duration 0)))"


@rule("listener-signatures")
class TestAnIfOfInstantsAsTheMovementOfAGesture:
    """An if whose branches are instants is an instant, so it may be the movement of an on-drag or
    an on-pointermove, and the .mtpc holds it as an animation whose step is an if."""

    @pytest.mark.parametrize(
        "written",
        [
            f"(on-drag c (as p) {CHOICE})",
            f"(on-pointermove c (as p) {CHOICE})",
            f"(on-pointermove (as p) {CHOICE})",
            f"(on-pointermove (as p) {CHOICE} (<= k 5))",
        ],
    )
    def test_an_if_of_two_moves(self, written):
        d = mtpc(canvas(written))
        (found,) = [o for o in d["objects"] if o["kind"] == written[1:].split()[0]]
        assert "target" not in found
        assert d["objects"][found["animation"]]["steps"][0] == "if"
        assert errors(raw_mtpc(canvas(written))) == []

    @pytest.mark.parametrize("kind", ["on-drag c", "on-pointermove c", "on-pointermove"])
    def test_an_if_with_a_branch_that_takes_time(self, kind):
        slow = CHOICE.replace("(duration 0)", "(duration 1)")
        compile_error(canvas(f"({kind} (as p) {slow})"))


@rule("listener-signatures")
class TestOneListenerOfAKindPerSource:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.135: the compiler accepts it")
    def test_two_clicks_on_one_shape(self):
        compile_error(
            "(real k 0) (scene s (circle c (r 1)))"
            " (canvas v s (on-click c (jump k 1)) (on-click c (jump k 2)))"
        )
