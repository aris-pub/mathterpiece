"""Conformance tests of the rule listener-signatures (docs/spec/reactivity.md)."""

from ..support import format_errors, moves, raw_mtpc
from ._shared import (
    MOVE,
    SCENE,
    STOP_PROPAGATION,
    accepted,
    canvas,
    compile_error,
    display,
    listener,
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

    @pytest.mark.parametrize(("written", "free"), [("", True), (" (tap-to-move false)", False)])
    def test_tap_to_move_on_an_on_drag(self, written, free):
        d = mtpc(canvas(f"(on-drag c c.pos{written})"))
        assert listener(d, "on-drag")["attrs"]["tap-to-move"]["free"] is free

    def test_a_tap_to_move_that_reads_a_variable(self):
        d = mtpc("(bool on false) " + canvas("(on-drag c c.pos (tap-to-move on))"))
        assert "bound" in listener(d, "on-drag")["attrs"]["tap-to-move"]

    @pytest.mark.parametrize("values", ["", " true true", " 1", " none"])
    def test_tap_to_move_holds_one_bool(self, values):
        compile_error(canvas(f"(on-drag c c.pos (tap-to-move{values}))"))

    def test_no_tap_to_move_on_another_listener(self):
        compile_error(canvas(f"(on-click c {MOVE} (tap-to-move false))"))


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
        assert listener["source"] == 2
        assert len(listener["guards"]) == 1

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
@rule("mtpc-listeners")
class TestTheMovementOfAGestureIsAnyInstant:
    """The movement of an on-drag or an on-pointermove may be any instant, such as a group of
    moves, and the .mtpc holds it as an animation when it is not one move."""

    @pytest.mark.parametrize(
        "written", [f"(on-drag c (as p) {GROUP})", f"(on-pointermove c (as p) {GROUP})"]
    )
    def test_a_group_of_two_moves_is_a_movement_group(self, written):
        d = mtpc(canvas(written))
        (found,) = [o for o in d["objects"] if o["kind"] == written[1:].split()[0]]
        assert found["movement"][0] == "with-lag"
        assert [m["target"] for m in moves(found)] == [
            [[d["names"]["k"], None]],
            [[d["names"]["j"], None]],
        ]
        assert format_errors(raw_mtpc(canvas(written))) == []

    def test_a_use_of_an_animation_of_two_moves_is_a_movement_group(self):
        src = (
            SCENE
            + "(animation put ((point at)) (at-once (move k (to at.x)) (move j (to at.y))))"
            + " (canvas v s (on-drag c (as p) (put p)))"
        )
        d = mtpc(src)
        (found,) = [o for o in d["objects"] if o["kind"] == "on-drag"]
        assert found["movement"][0] == "with-lag"

    def test_one_move_keeps_its_target_and_its_end(self):
        d = mtpc(canvas("(on-drag c (as p) (move c.pos (to p)))"))
        (found,) = [o for o in d["objects"] if o["kind"] == "on-drag"]
        (move,) = moves(found)
        assert move["target"] == [[d["names"]["c"], "pos"]]
        assert move["to"] == ["local", "point", "p"]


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
        assert found["movement"][0] == "if"
        assert format_errors(raw_mtpc(canvas(written))) == []

    @pytest.mark.parametrize("kind", ["on-drag c", "on-pointermove c", "on-pointermove"])
    def test_an_if_with_a_branch_that_takes_time(self, kind):
        slow = CHOICE.replace("(duration 0)", "(duration 1)")
        compile_error(canvas(f"({kind} (as p) {slow})"))


@rule("listener-signatures")
class TestOneListenerOfAKindPerSource:
    def test_two_clicks_on_one_shape(self):
        compile_error(
            "(real k 0) (scene s (circle c (r 1)))"
            " (canvas v s (on-click c (jump k 1)) (on-click c (jump k 2)))"
        )


HELPERS = (
    "(movement grow k (to 1)) (animation put ((point at)) (move q (to at)))"
    " (func[movement] go () (move k (to 1))) (list[movement] ms {(move k (to 1))}) (bool on true) "
)
NO_SOURCE = [
    "(move k (to 1) (duration 1))",
    "(jump k (+ k 1))",
    "(in-order (move k (to 1)) (wait 1) (jump j 2))",
    "(if on (move k (to 1)) (move j (to 1)))",
    "(let ((a 1)) (move k (to a)))",
    "grow",
    "(go)",
    "(put q)",
    "ms[0]",
    "(as p) (move q (to p))",
    "(as p) (put p)",
    "(as p) (put p) (<= q.x 5)",
    "(jump k 1) (active on) (priority 3) (stop-propagation true) doc@'d' (<= k 5)",
]


def with_helpers(listeners: str) -> str:
    return f"{SCENE}{HELPERS}(canvas v s {listeners})"


@rule("listener-signatures")
@rule("mtpc-listeners")
class TestAnOnClickWithNoSource:
    """An on-click with no source is triggered by a click anywhere on its canvas."""

    @pytest.mark.parametrize("written", NO_SOURCE)
    def test_its_source_is_null_and_its_parent_is_the_canvas(self, written):
        src = with_helpers(f"(on-click {written})")
        d = mtpc(src)
        found = listener(d, "on-click")
        assert found["source"] is None
        assert found["parent"] == d["names"]["v"]
        assert found["as"] == ("p" if "(as p)" in written else None)
        assert len(found["guards"]) == written.count("(<= ")
        assert format_errors(raw_mtpc(src)) == []

    @pytest.mark.parametrize("around", ["(let ((i 2)) {})", "(foreach i 1 {})"])
    def test_in_a_let_or_a_foreach(self, around):
        d = mtpc(canvas(around.format("(on-click (jump k i))")))
        assert listener(d, "on-click")["source"] is None

    def test_beside_an_on_click_on_a_shape(self):
        accepted(canvas("(on-click (jump k 1)) (on-click c (jump j 1)) (on-click g (jump j 2))"))

    @pytest.mark.parametrize(
        "two",
        [
            "(on-click (jump k 1)) (on-click (jump j 1))",
            "(on-click (as p) (move q (to p))) (on-click (jump j 1))",
            "(on-click (as p) (move q (to p))) (on-click (as r) (jump k r.x))",
            "(on-click grow) (on-click ms[0])",
            "(foreach i 2 (on-click (jump k i)))",
        ],
    )
    def test_two_in_one_canvas(self, two):
        compile_error(with_helpers(two))

    def test_one_in_each_of_two_canvases(self):
        accepted(canvas("(on-click (jump k 1))") + " (canvas w s (on-click (jump k 2)))")

    @pytest.mark.parametrize("kind", ["on-release", "on-dragstart", "on-dragend", "on-enter"])
    def test_the_other_listeners_need_a_source(self, kind):
        rejected(canvas(f"({kind} (jump k 1))"))
        rejected(canvas(f"({kind} (as p) (move q (to p)))"))

    @pytest.mark.parametrize(
        "written", ["", "c", "k", "(as p)", "(when on (jump k 1))", "(go) (go)", "none (jump k 1)"]
    )
    def test_what_is_still_an_error(self, written):
        rejected(with_helpers(f"(on-click {written})"))


@rule("listener-signatures")
class TestAnOnPointermoveWithNoSource:
    @pytest.mark.parametrize(
        "two",
        [
            "(on-pointermove (jump k 1)) (on-pointermove (jump j 1))",
            "(on-pointermove (as p) (jump q p)) (on-pointermove (jump j 1))",
            "(on-pointermove (as p) (jump q p)) (on-pointermove (as r) (jump k r.x))",
            "(on-pointermove q) (on-pointermove c.pos)",
            "(foreach i 2 (on-pointermove (as p) (jump k i)))",
        ],
    )
    def test_two_in_one_canvas(self, two):
        compile_error(with_helpers(two))

    def test_one_that_moves_two(self):
        accepted(with_helpers("(on-pointermove (as p) (at-once (jump q p) (jump c.pos p)))"))

    def test_beside_one_on_a_shape(self):
        accepted(with_helpers("(on-pointermove q) (on-pointermove c (as p) (jump k p.x))"))

    def test_one_in_each_of_two_canvases(self):
        accepted(
            canvas("(on-pointermove (jump k 1))") + " (canvas w s (on-pointermove (jump k 2)))"
        )


WRITTEN = (
    "(func[movement] go () (move k (to 1))) (func[movement] put ((real x)) (move k (to x)))"
    " (func[movement] slow ((real x)) (move k (to x) (duration 1)))"
    " (func[movement] rep ((int i) (real x)) (if (<= i 0) (move k (to x)) (rep (- i 1) x)))"
    " (list[movement] ms {(move k (to 1))}) (int n 1 (>= 0) (<= 3))"
)


@rule("listener-signatures")
class TestAnExpressionThatEvaluatesToAMovement:
    """A listener takes any expression that evaluates to a movement, as a button does."""

    CALLS = ["(go)", "(put 2)", "(rep 2 1)", "(rep n k)", "((fn ((real x)) (move k (to x))) 2)"]

    @pytest.mark.parametrize("kind", KINDS)
    @pytest.mark.parametrize(
        "movement", [*CALLS, "(let ((a 1)) (move k (to a)))", "(let ((a 1)) (put a))"]
    )
    def test_the_movement_of_a_listener(self, kind, movement):
        accepted(SCENE + WRITTEN + f" (canvas v s ({kind} c {movement}))")
        accepted(SCENE + WRITTEN + f" (canvas v s ({kind} c {movement} (<= k 5)))")
        accepted(SCENE + WRITTEN + f" (button b {movement})")

    @pytest.mark.parametrize("kind", KINDS[:6])
    def test_an_item_of_a_list_of_movements(self, kind):
        accepted(SCENE + WRITTEN + f" (canvas v s ({kind} c ms[0]))")

    def test_the_movement_that_the_mtpc_holds(self):
        d = mtpc(SCENE + WRITTEN + " (canvas v s (on-click c (put 2)))")
        (move,) = moves(listener(d, "on-click"))
        assert move["target"] == [[d["names"]["k"], None]]
        assert move["to"] == ["value", "real", 2]

    @pytest.mark.parametrize("kind", ["on-drag", "on-pointermove"])
    def test_the_movement_of_a_gesture_is_an_instant(self, kind):
        for movement in ("(put p.x)", "(put p.y)", "(rep n p.x)"):
            accepted(SCENE + WRITTEN + f" (canvas v s ({kind} c (as p) {movement}))")
        for movement in ("(slow 1)", "(slow p.x)", "(in-order (put 1) (slow p.x))"):
            compile_error(SCENE + WRITTEN + f" (canvas v s ({kind} c (as p) {movement}))")

    @pytest.mark.parametrize("kind", KINDS)
    def test_a_call_that_is_no_movement(self, kind):
        number = " (func number ((real x)) (+ x 1))"
        compile_error(SCENE + number + f" (canvas v s ({kind} c (number 1)))")

    @pytest.mark.parametrize("kind", KINDS)
    def test_a_call_that_may_be_none(self, kind):
        maybe = " (func[movement|none] maybe () (when (> k 1) (move k (to 1))))"
        compile_error(SCENE + maybe + f" (canvas v s ({kind} c (maybe)))")
