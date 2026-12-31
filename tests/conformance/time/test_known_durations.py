"""Conformance tests of the rule known-durations (docs/spec/time.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import SCENE, accepted, button, compile_error, effect, moves, mtpc, pytest, rule

UNKNOWN = [
    ("(real a 1) ", "(* 2 a)"),
    (SCENE, "c.r"),
    ("(import rand rand) (rand-seed sd 1) ", "(rand 1 2)"),
]


@rule("known-durations")
class TestKnownDurations:
    @pytest.mark.parametrize("before,expression", UNKNOWN)
    def test_a_duration_that_is_not_known_when_compiling(self, before, expression):
        compile_error(button(f"(move k (to 1) (duration {expression}))", before))

    def test_a_duration_that_is_known_when_compiling(self):
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", "(real a const@1) "))
        (step,) = moves(effect(d))
        assert step["duration"] == 2

    @examples(30)
    @example(0.0)
    @given(st.floats(0, 1e6, allow_nan=False))
    def test_every_known_duration_is_written(self, a):
        d = mtpc(button("(move k (to 1) (duration (* 2 a)))", f"(real a const@{a!r}) "))
        (step,) = moves(effect(d))
        assert step["duration"] == 2 * a

    def test_a_lag_that_is_not_known_when_compiling(self):
        accepted(button("(move k (to 1) (duration 1) (lag a))", "(real a const@1) "))
        compile_error(button("(move k (to 1) (duration 1) (lag a))", "(real a 1) "))

    def test_rounds_that_are_not_known_when_compiling(self):
        accepted(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n const@2) "))
        compile_error(button("(in-order (rounds n) (move k (to 1) (duration 1)))", "(int n 2) "))

    @pytest.mark.parametrize("before,expression", UNKNOWN)
    def test_the_to_may_read_any_container(self, before, expression):
        accepted(button(f"(move k (to {expression}) (duration 1))", before))

    @pytest.mark.parametrize("head", ["with-lag", "in-order", "at-once"])
    @pytest.mark.parametrize("item", ["(rounds {})", "(lag {})", "(defaults (duration {}))"])
    def test_the_times_of_a_movement_group(self, head, item):
        group = f"({head} {item.format('n')} (move k (to 1)) (move j (to 0) (duration 1)))"
        compile_error(button(group, "(int n 1 (>= 1) (<= 5)) "))
        compile_error(button(group, "(int m 1 (>= 1) (<= 5)) (int n const@m (>= 1)) "))
        accepted(button(group, "(int n const@1) "))

    def test_the_lag_in_the_defaults_of_a_movement_group(self):
        group = "(with-lag (defaults (lag n)) (move k (to 1) (duration 1)) (move j (to 0)))"
        compile_error(button(group, "(real n 1 (>= 1) (<= 5)) "))
        accepted(button(group, "(real n const@1) "))

    @pytest.mark.parametrize("item", ["(rounds n)", "(lag n)", "(defaults (duration n))"])
    def test_a_movement_group_in_the_body_of_an_animation(self, item):
        before = (
            "(int m 1 (>= 1) (<= 5)) (int c const@2)"
            f" (animation a (((int (>= 1)) n)) (with-lag {item} (move k (to 1) (duration 1))))"
        )
        accepted(button("(a 2)", before))
        accepted(button("(a c)", before))
        compile_error(button("(a m)", before))

    def test_a_movement_group_in_a_foreach(self):
        group = "(in-order (foreach i 2 (with-lag (rounds (+ i 1)) (move k (to 1) (duration 1)))))"
        accepted(button(group))


@rule("known-durations")
class TestAFunctionThatCallsItself:
    F = (
        "(int n 3 (>= 0) (<= 9)) (func[movement] f ((int i))"
        " (if (<= i 0) (move k (to 0) (duration 1)) {})) "
    )

    @pytest.mark.parametrize(
        "more",
        [
            "(f (- i 1))",
            "(at-once (move j (to i) (duration 1)) (f (- i 1)))",
            "(in-order (move j (to i)) (f (- i 1)))",
            "(if (= i 1) (move j (to 1) (duration 1)) (f (- i 1)))",
        ],
    )
    def test_every_call_lasts_the_same_time(self, more):
        accepted(button("(f n)", self.F.format(more)))

    @pytest.mark.parametrize("use", ["(f n)", "(f 3)", "(move j (to 1))"])
    @pytest.mark.parametrize(
        "more",
        [
            "(in-order (move j (to i) (duration 1)) (f (- i 1)))",
            "(in-order (wait 1) (if (= i 1) (move j (to 1) (duration 1)) (f (- i 1))))",
            "(if (= i 1) (move j (to 1) (duration 2)) (f (- i 1)))",
        ],
    )
    def test_calls_that_last_longer_with_more_steps(self, more, use):
        compile_error(button(use, self.F.format(more)))


FREE = "(real q 1 (>= 0)) (int n 2 (>= 1) (<= 5)) (bool on true) (real h const@2) "
FUNC = "(func[movement] a ((nonneg t)) {}) "
ANIMATION = "(animation a ((nonneg t)) {}) "


@rule("known-durations")
@pytest.mark.parametrize("head", [FUNC, ANIMATION])
class TestATimeThatAnArgumentGives:
    """The body of a function or an animation is written in place of each use, with the arguments of
    that use."""

    LASTS = "(move k (to 2) (duration t))"

    @pytest.mark.parametrize(
        "body",
        [
            LASTS,
            "(move k (to 2) (lag t))",
            "(move k (to 2) (duration (* 2 t)))",
            "(at-once (move k (to 2) (duration t)))",
            "(at-once (defaults (duration t)) (move k (to 2)))",
            "(with-lag (defaults (lag t)) (move k (to 2)))",
            "(let ((u t)) (move k (to 2) (duration u)))",
        ],
    )
    def test_an_argument_that_is_not_known(self, head, body):
        before = FREE + head.format(body)
        for x in ("2", "h", "(* 2 h)"):
            accepted(button(f"(a {x})", before))
        for x in ("q", "(* 2 q)", "(+ q h)"):
            compile_error(button(f"(a {x})", before))

    def test_an_argument_that_no_time_reads(self, head):
        accepted(button("(a q)", FREE + head.format("(move k (to t) (duration 1))")))

    def test_a_second_use_with_an_argument_that_is_not_known(self, head):
        before = FREE + head.format(self.LASTS)
        d = mtpc(button("(a 2)", before) + " (button b2 (a 3))")
        assert [moves(effect(d, x))[0]["duration"] for x in ("b", "b2")] == [2, 3]
        compile_error(button("(a 2)", before) + " (button b2 (a q))")

    def test_a_use_in_the_argument_of_a_use(self, head):
        both = "(at-once m (move j (to 1) (duration t)))"
        before = FREE + head.replace("t)", "t) (movement m)").format(both)
        d = mtpc(button("(a 1 (let ((x k)) (move k (to x) (duration 5))))", before))
        assert [m["duration"] for m in moves(effect(d))] == [5, 1]
        d = mtpc(
            button("(in-order (a 1 (in-order (wait 3) (a 2 (move none (duration 4))))))", before)
        )
        assert [m["duration"] for m in moves(effect(d))] == [2, 1]

    @pytest.mark.parametrize("around", [FUNC, ANIMATION])
    def test_a_use_in_the_body_of_another(self, head, around):
        other = around.replace(" a ", " o ")
        before = FREE + head.format(self.LASTS)
        d = mtpc(button("(o 2)", before + other.format("(a (+ t 1))")))
        assert moves(effect(d))[0]["duration"] == 3
        compile_error(button("(o q)", before + other.format("(a (+ t 1))")))
        # The body is checked whether or not a writer uses it (Rule check-bodies-once).
        compile_error(button("(move j (to 1))", before + other.format("(a q)")))
        compile_error(button("(move j (to 1))", before + other.format("(a (+ t q))")))

    @pytest.mark.parametrize("given", ["q", "(* 2 q)"])
    def test_the_places_of_a_use(self, head, given):
        before = FREE + head.format(self.LASTS)
        for use in (
            "(let ((m (a {}))) m)",
            "(at-once (foreach x {{{}}} (a x)))",
            "(if on (a {0}) (a {0}))",
        ):
            accepted(button(use.format("2"), before))
            compile_error(button(use.format(given), before))

    def test_two_branches_that_last_different_times(self, head):
        body = f"(if on {self.LASTS} (move k (to 3) (duration 1)))"
        before = FREE + head.format(body)
        accepted(button("(a 1)", before))
        compile_error(button("(a 2)", before))
        accepted(button("(at-once (a 1))", before))
        compile_error(button("(at-once (a 2))", before))

    def test_two_branches_that_take_the_duration_of_the_group(self, head):
        before = FREE + head.format(
            "(at-once (defaults (duration 2)) (if on (move k (to 1) (duration t)) (move k (to 2))))"
        )
        accepted(button("(a 2)", before))
        compile_error(button("(a 1)", before))

    def test_two_branches_with_different_lags(self, head):
        body = "(at-once (wait 1) (if on (move k (to 1) (lag t)) (move k (to 2) (lag 1))))"
        before = FREE + head.format(body)
        accepted(button("(a 1)", before))
        compile_error(button("(a 2)", before))

    @pytest.mark.parametrize("use", ["{}", "(in-order (wait 1) {})"])
    def test_a_branch_that_is_a_use(self, head, use):
        before = FREE + head.format("(move k (to t) (duration 1))")
        choice = use.format("(if on (a q) (move k (to 1) (duration {})))")
        accepted(button(choice.format(1), before))
        compile_error(button(choice.format(2), before))


@rule("known-durations")
class TestTheRoundsThatAnArgumentGives:
    def test_an_argument_that_is_not_known(self):
        group = "(in-order (rounds i) (move k (to 2) (duration 1)))"
        for head in ("func[movement]", "animation"):
            before = FREE + f"({head} a (((int (>= 1)) i)) {group}) "
            accepted(button("(a 2)", before))
            compile_error(button("(a n)", before))


@rule("known-durations")
class TestACallThatRunsOnlyOneBranch:
    def test_a_time_in_the_branch_that_does_not_run(self):
        before = FREE + (
            "(func[movement] a ((int i) (nonneg t))"
            " (if (<= i 0) (move k (to t)) (move k (to 2) (duration t)))) "
        )
        accepted(button("(a 0 q)", before))
        compile_error(button("(a 1 q)", before))


@rule("known-durations")
class TestAFunctionThatCallsItselfInABranch:
    F = (
        FREE
        + "(func[movement] f ((int i)) (if (<= i 0) (move k (to 0) (duration 1)) (f (- i 1)))) "
    )

    @pytest.mark.parametrize("given", ["n", "3"])
    @pytest.mark.parametrize("use", ["{}", "(in-order (wait 1) {})"])
    def test_a_call_in_one_of_two_branches(self, given, use):
        choice = use.format(f"(if on (f {given}) (move k (to 1) (duration {{}})))")
        accepted(button(choice.format(1), self.F))
        compile_error(button(choice.format(2), self.F))

    @rule("call-depth-proof")
    def test_the_depth_is_proved_though_the_duration_is_known(self):
        compile_error(button("(f m)", self.F + "(int m 2) "))

    @rule("movement-duration", "mtpc-calls")
    def test_a_function_that_may_evaluate_to_none(self):
        # Whether the call lasts 0 seconds depends on the number of its steps.
        for last, more in (
            ("none", "(in-order (move k (to i) (duration 1)) (f (- i 1)))"),
            ("(move k (to i) (duration 1))", "(if (= i 1) none (f (- i 1)))"),
        ):
            before = FREE + f"(func[movement|none] f ((int i)) (if (<= i 0) {last} {more})) "
            source = button("(in-order (f n) (move j (to 1)))", before)
            accepted(source)
            call = effect(mtpc(source))[2]["members"][0]
            assert call[0] == "call" and call[2] == 0


@rule("known-durations", "written-values")
class TestAnAnimationOfACopyOfAForeach:
    """The body reads the name of the foreach, which has a value in the copy that a use names."""

    GO = (
        "(real k 0 (<= 5))"
        " (foreach i 3 (let ((j (* 2 i))) (animation @'go-{i}' (((real (>= 0)) x))"
        " (move k (to (+ i x)) (duration (+ j x)))))) "
    )

    def test_its_duration(self):
        for use, lasts in (("(go-1 2)", 4), ("(go-2 2)", 6), ("(go-0 1)", 1)):
            (step,) = moves(effect(mtpc(self.GO + f"(button b {use})")))
            assert step["duration"] == lasts
        both = "(animation all () (in-order (go-1 2) (go-2 1))) (button b (all))"
        assert [m["duration"] for m in moves(effect(mtpc(self.GO + both)))] == [4, 5]

    def test_in_another_file(self, tmp_path):
        lib = self.GO.replace("(real k 0 (<= 5))", "").replace("(move k (to (+ i x))", "(move none")
        (tmp_path / "lib.mtp").write_text(lib, encoding="utf-8")
        for start, use in (("(import lib)", "(lib.go-2 2)"), ("(import lib go-2)", "(go-2 2)")):
            accepted(f"{start} (button b {use})", tmp_path / "main.mtp")

    @pytest.mark.parametrize("use", ["(go-1 5)", "(go-2 4)", "(go-1 k)"])
    def test_a_value_that_breaks_a_condition_and_a_time_that_is_not_known(self, use):
        compile_error(self.GO + f"(button b {use})")
