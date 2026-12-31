"""Conformance tests of an if, a when or a cond whose branches are movements, written where a
movement goes (Rules the-types, mtpc-movements and known-condition-takes-one-branch)."""

from ._shared import (
    K,
    accepted,
    button,
    compile_error,
    effect,
    group,
    moves,
    mtpc,
    obj,
    pytest,
    rule,
    target,
)

GO = (
    "(animation go () (move k (to 1) (duration 1)))\n"
    "(animation st () (move k (to 0) (duration 1)))\n"
)
FREE = "(bool t true)\n" + GO
KNOWN = "(bool t const@false)\n" + GO


def ends(d: dict, movement: list) -> list:
    """The name and the attribute of the target of each move of a movement, with its to."""
    return [(*target(d, m), m["to"][2]) for m in moves(movement)]


@rule("known-condition-takes-one-branch")
class TestATestKnownWhenCompiling:
    @pytest.mark.parametrize(
        "movement",
        ["(if t (go) (st))", "(cond (t (go)) (else (st)))", "(if (not t) (st) (go))"],
    )
    def test_only_the_branch_taken_is_written(self, movement):
        d = mtpc(button(movement, KNOWN))
        assert ends(d, effect(d)) == [("k", None, 0)]
        assert "if" not in str(effect(d))

    def test_in_a_movement_group(self):
        d = mtpc(button("(in-order (if t (go) (st)) (wait 1))", KNOWN))
        assert effect(d)[0] == "with-lag"
        assert ends(d, effect(d)) == [("k", None, 0)]

    def test_a_when_whose_test_is_true(self):
        d = mtpc(button("(when (not t) (go))", KNOWN))
        assert ends(d, effect(d)) == [("k", None, 1)]

    def test_the_branch_not_taken_is_not_checked(self):
        accepted(button("(if t (move k (to 1)) (move k (to 'a')))", "(bool t const@true) "))


@rule("mtpc-movements")
class TestATestKnownOnlyWhileDrawing:
    def test_the_effect_of_a_button(self):
        d = mtpc(button("(if t (go) (st))", FREE))
        step = effect(d)
        assert step[0] == "if"
        assert step[2] == ["read", "bool", d["names"]["t"], None]
        assert ends(d, step[3]) == [("k", None, 1)]
        assert ends(d, step[4]) == [("k", None, 0)]

    def test_a_cond(self):
        d = mtpc(button("(cond (t (go)) ((> k 2) (st)) (else (move k (to 5) (duration 1))))", FREE))
        step = effect(d)
        assert step[0] == "if"
        assert step[4][0] == "if"
        assert ends(d, step) == [("k", None, 1), ("k", None, 0), ("k", None, 5)]

    def test_in_a_movement_group(self):
        d = mtpc(button("(in-order (if t (go) (st)) (wait 1))", FREE))
        step = effect(d)
        first, second = group(step)["members"]
        assert first[0] == "if"
        assert second[2]["target"] is None and second[2]["duration"] == 1

    def test_the_defaults_of_the_group_reach_the_branches(self):
        d = mtpc(
            button(
                "(in-order (defaults (duration 2)) (if t (move k (to 1)) (move j (to 1))))", FREE
            )
        )
        assert group(effect(d))["defaults"]["duration"] == 2
        assert [m["duration"] for m in moves(effect(d))] == [None, None]

    def test_a_when_whose_test_is_not_known(self):
        # (when t m) is (if t m none), and none is no movement (Rule mover-signatures).
        compile_error(button("(when t (go))", FREE))

    def test_the_movement_of_a_listener(self):
        scene = "(scene s (circle c (r 1)))\n"
        d = mtpc(f"{K}{FREE}{scene}(canvas v s (on-click c (if t (go) (st))))")
        listener = next(o for o in d["objects"] if o["kind"] == "on-click")
        assert listener["movement"][0] == "if"
        compile_error(f"{K}{FREE}{scene}(canvas v s (on-click c (when t (go))))")

    def test_the_body_of_an_animation(self):
        d = mtpc(button("(both)", FREE + "(animation both () (if t (go) (st)))\n"))
        assert effect(d)[0] == "if"
        compile_error(
            button(
                "(at-once (both) (move k (to 3) (duration 1)))",
                FREE + "(animation both () (if t (go) (st)))\n",
            )
        )


@rule("known-durations")
class TestTheDurationOfAMovementChosenWhileDrawing:
    def test_two_branches_of_the_same_duration(self):
        accepted(
            button("(if t (move k (to 1) (duration 1)) (in-order (wait 0.5) (wait 0.5)))", FREE)
        )

    def test_two_branches_of_different_durations(self):
        compile_error(
            button("(if t (move k (to 1) (duration 1)) (move k (to 0) (duration 2)))", FREE)
        )

    def test_two_branches_of_different_durations_in_a_group(self):
        compile_error(
            button("(in-order (if t (move k (to 1) (duration 1)) (wait 2)) (move j (to 1)))", FREE)
        )


@rule("movements-at-once")
class TestTheWritesOfBothBranches:
    def test_two_branches_that_write_the_same_container(self):
        accepted(button("(if t (go) (st))", FREE))

    @pytest.mark.parametrize(
        "branches", ["(go) (move j (to 1) (duration 1))", "(move j (to 1) (duration 1)) (st)"]
    )
    def test_a_branch_and_another_member_that_write_the_same_container(self, branches):
        compile_error(button(f"(at-once (if t {branches}) (move k (to 2) (duration 1)))", FREE))
        accepted(button(f"(in-order (if t {branches}) (move k (to 2) (duration 1)))", FREE))


@rule("writable-targets")
class TestTheTargetsOfBothBranches:
    @pytest.mark.parametrize("branches", ["(go) (move c (to 1))", "(move c (to 1)) (st)"])
    def test_a_branch_that_writes_to_a_const(self, branches):
        compile_error(button(f"(if t {branches})", FREE + "(real c const@1) "))


@rule("writer-guards")
class TestGuardsAndBranches:
    def test_a_guard_on_a_container_that_only_one_branch_writes(self):
        d = mtpc(button("(if t (go) (move j (to 9) (duration 1))) (<= j 5)", FREE))
        (clamp,) = d["objects"][d["names"]["b"]]["guards"]
        assert d["objects"][clamp["container"][0]]["name"] == "j"

    def test_a_guard_on_a_container_that_no_branch_writes(self):
        compile_error(button("(if t (go) (st)) (<= j 5)", FREE))

    @pytest.mark.parametrize(
        "guard",
        ["(if t (<= k 1) (<= k 2))", "(when t (<= k 1))", "(cond (t (<= k 1)) (else (<= k 2)))"],
    )
    def test_an_if_in_the_place_of_a_guard(self, guard):
        compile_error(button(f"(go) {guard}", FREE))
        compile_error(f"{K}{FREE}(slider s k (from 0) (to 1) {guard})")


SHAPES = "(circle c) (circle d (y k)) (circle e)"
STEP = "(in-order (move c.x (to i)) (f (- i 1)))"
LET = "(let ((w c) (a (* 2 i))) (in-order (move w.x (to a)) (f (- i 1))))"
VIEWS = "(canvas v c) (canvas w d) (canvas u e) "


@rule("mtpc-calls", "mtpc-functions", "mtpc-movements")
class TestACallOfAFunctionThatCallsItself:
    F = (
        "(int n 3 (>= 0) (<= 9)) (scene s (circle c)) (func[movement] f ((int i))"
        f" (if (<= i 0) (move k (to 0)) {STEP})) "
    )

    @pytest.mark.parametrize("given", ["n", "3"])
    def test_it_is_written_as_a_call(self, given):
        d = mtpc(button(f"(f {given})", self.F))
        assert effect(d)[:1] + effect(d)[2:3] == ["call", 0]
        (f,) = d["functions"]
        test, last, more = f["body"][2:]
        assert ends(d, last) == [("k", None, 0)]
        first, second = group(more)["members"]
        assert target(d, first[2]) == ("c", "x")
        assert first[2]["to"][0] == "local"
        assert second[:1] + second[2:3] == ["call", 0]

    def test_a_let_that_names_the_shape_that_it_writes_to(self):
        source = button("(f n)", self.F.replace(STEP, LET))
        accepted(source)
        d = mtpc(source)
        assert target(d, moves(d["functions"][0]["body"])[1]) == ("c", "x")

    @pytest.mark.parametrize("given", ["n", "100"])
    def test_a_function_that_calls_itself_twice_in_each_step(self, given):
        # Only the .mtpc is made here: a page that plays the movement has too many steps to end.
        f = (
            "(int n 3 (>= 0) (<= 100)) (func[movement] f ((int i))"
            " (if (<= i 0) (move k (to 0)) (in-order (f (- i 1)) (f (- i 1))))) "
        )
        assert effect(mtpc(button(f"(f {given})", f)))[0] == "call"

    def test_the_canvases_that_show_what_it_writes(self):
        d = mtpc(button("(f n)", self.F.replace("(circle c)", SHAPES) + VIEWS))
        shown = [d["objects"][i]["name"] for i in obj(d, "b")["canvases"]]
        assert shown == ["v", "w"]
