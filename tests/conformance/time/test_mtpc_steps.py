"""Conformance tests of an if, a when or a cond whose branches are movements, written where a
movement goes (Rules the-types, mtpc-movements and known-condition-takes-one-branch)."""

from ._shared import K, accepted, button, compile_error, effect, moves, mtpc, pytest, rule, target

GO = (
    "(animation go () (move k (to 1) (duration 1)))\n"
    "(animation st () (move k (to 0) (duration 1)))\n"
)
FREE = "(bool t true)\n" + GO
KNOWN = "(bool t const@false)\n" + GO


def ends(d: dict, step: list) -> list:
    """The name and the attribute of the target of each move of a tree of steps, with its to."""
    out = []
    for m in moves(step):
        to = d["objects"][m[2]]["to"]
        out.append((*target(d, m), to.get("free")))
    return out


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
        assert effect(d)[0] == "in-order"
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
        assert "bound" in step[1]
        assert ends(d, step[2]) == [("k", None, 1)]
        assert ends(d, step[3]) == [("k", None, 0)]

    def test_a_cond(self):
        d = mtpc(button("(cond (t (go)) ((> k 2) (st)) (else (move k (to 5) (duration 1))))", FREE))
        step = effect(d)
        assert step[0] == "if"
        assert step[3][0] == "if"
        assert ends(d, step) == [("k", None, 1), ("k", None, 0), ("k", None, 5)]

    def test_in_a_movement_group(self):
        d = mtpc(button("(in-order (if t (go) (st)) (wait 1))", FREE))
        step = effect(d)
        assert step[0] == "in-order"
        assert step[1][0] == "if"
        assert step[2] == ["wait", 1]

    def test_the_defaults_of_the_group_reach_the_branches(self):
        d = mtpc(
            button(
                "(in-order (defaults (duration 2)) (if t (move k (to 1)) (move j (to 1))))", FREE
            )
        )
        assert [m[3] for m in moves(effect(d))] == [2, 2]

    def test_a_when_whose_test_is_not_known(self):
        # (when t m) is (if t m none), and none is no movement (Rule mover-signatures).
        compile_error(button("(when t (go))", FREE))

    def test_the_movement_of_a_listener(self):
        scene = "(scene s (circle c (r 1)))\n"
        d = mtpc(f"{K}{FREE}{scene}(canvas v s (on-click c (if t (go) (st))))")
        listener = next(o for o in d["objects"] if o["kind"] == "on-click")
        assert d["objects"][listener["animation"]]["steps"][0] == "if"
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
        (clamp,) = d["objects"][d["names"]["b"]]["conditions"]
        assert d["objects"][clamp["target"][0]]["name"] == "j"

    def test_a_guard_on_a_container_that_no_branch_writes(self):
        compile_error(button("(if t (go) (st)) (<= j 5)", FREE))

    @pytest.mark.parametrize(
        "guard",
        ["(if t (<= k 1) (<= k 2))", "(when t (<= k 1))", "(cond (t (<= k 1)) (else (<= k 2)))"],
    )
    def test_an_if_in_the_place_of_a_guard(self, guard):
        compile_error(button(f"(go) {guard}", FREE))
        compile_error(f"{K}{FREE}(slider s k {guard})")
