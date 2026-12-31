"""Conformance tests of the rule movement-defaults (docs/spec/time.md).

The lag of each member is checked with the runtime, since version 1 of the .mtpc writes no lag."""

from ._shared import button, effect, group, moves, mtpc, pytest, rule


def durations(src: str) -> list:
    return [step["duration"] for step in moves(effect(mtpc(src)))]


@rule("movement-defaults")
class TestMovementDefaults:
    def test_a_movement_with_no_duration_is_written_without_one(self):
        assert durations(button("(move k (to 1))")) == [None]

    def test_a_member_takes_the_duration_of_the_defaults_of_its_group(self):
        src = "(in-order (defaults (duration 0.5)) (move k (to 1)) (move j (to 1) (duration 2)))"
        assert durations(button(src)) == [None, 2]

    def test_a_member_takes_the_ease_of_the_defaults_of_its_group(self):
        square = "(func sq ((real t)) (* t t)) "
        d = mtpc(button("(in-order (defaults (duration 1) (ease sq)) (move k (to 1)))", square))
        defaults = group(effect(d))["defaults"]
        assert defaults["duration"] == 1 and defaults["ease"][0] in ("function", "fn")

    @pytest.mark.parametrize(
        "member",
        [
            "(move k (from 0) (to 1))",
            "(move k (to 1) (from 0))",
            "(if (> j 0) (move k (from 0) (to 1)) (move k (from 2) (to 1)))",
            "(let ((e 1)) (move k (from 0) (to e)))",
            "(foreach e 1 (move k (from 0) (to e)))",
        ],
    )
    @pytest.mark.parametrize("head", ["in-order", "at-once", "with-lag"])
    def test_a_movement_with_a_from_takes_them_too(self, head, member):
        found = durations(button(f"({head} (defaults (duration 0.5)) {member} (move j (to 1)))"))
        assert found[-1] is None
        assert set(found[:-1]) == {0, 0.5}

    def test_a_movement_with_a_from_keeps_its_own_duration_and_ease(self):
        square = "(func sq ((real t)) (* t t)) (func cube ((real t)) (* t t t)) "
        src = (
            "(in-order (defaults (duration 0.5) (ease sq))"
            " (move k (from 0) (to 1) (duration 2) (ease cube)) (move j (from 0) (to 1)))"
        )
        steps = moves(effect(mtpc(button(src, square))))
        assert [s["duration"] for s in steps] == [0, 2, 0, 0.5]
        eases = [str(s["ease"]) for s in steps]
        assert eases[0] == eases[2] == "None"
        assert eases[1] != eases[3] != "None"

    def test_the_defaults_mean_what_they_mean_where_they_are_written(self):
        # The d of the defaults is the variable, and not the name of the foreach.
        src = "(in-order (defaults (duration d)) (foreach d 1 (move k (from 0) (to d))))"
        assert durations(button(src, "(real d const@3) ")) == [0, 3]

    @pytest.mark.parametrize(
        "member",
        [
            "(in-order (jump k 0) (move k (to 1)))",
            "(at-once (move k (from 0) (to 1)))",
            "(slide)",
        ],
    )
    def test_a_from_inside_another_group_or_an_animation_does_not(self, member):
        slide = "(animation slide () (move k (from 0) (to 1))) "
        found = durations(button(f"(in-order (defaults (duration 0.5)) {member})", slide))
        assert found == [0, None]

    def test_the_defaults_of_a_group_do_not_reach_the_members_of_its_members(self):
        src = "(in-order (defaults (duration 0.5)) (at-once (move k (to 1))) (move j (to 1)))"
        assert durations(button(src)) == [None, None]
