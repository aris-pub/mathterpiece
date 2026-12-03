"""Conformance tests of the rule movements-at-once (docs/spec/concurrency.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    SCENE,
    accepted,
    compile_error,
    pytest,
    rule,
)


def button(movement: str) -> str:
    return f"{SCENE}(button b {movement})"


@rule("movements-at-once")
class TestMovementsAtOnce:
    def test_two_movements_of_one_container_that_start_together(self):
        accepted(button("(at-once (move k (to 2) (duration 1)) (move j (to 3) (duration 1)))"))
        compile_error(button("(at-once (move k (to 2) (duration 1)) (move k (to 3) (duration 1)))"))

    def test_two_movements_of_duration_0_that_start_together(self):
        accepted(button("(at-once (move k (to 2) (duration 0)) (move j (to 3) (duration 0)))"))
        compile_error(button("(at-once (move k (to 2) (duration 0)) (move k (to 3) (duration 0)))"))

    def test_a_movement_that_starts_after_the_other_ends(self):
        accepted(
            button("(at-once (move k (to 0) (duration 0)) (in-order (wait 2) (move k (to 1))))")
        )

    def test_an_in_order_of_two_movements_of_one_container(self):
        accepted(button("(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"))

    def test_a_movement_inside_a_member(self):
        accepted(
            button(
                "(at-once (in-order (move j (to 1) (duration 1)) (move k (to 1) (duration 1)))"
                " (move k (to 2) (duration 1)))"
            )
        )
        compile_error(
            button(
                "(at-once (in-order (move j (to 1) (duration 1)) (move k (to 1) (duration 1)))"
                " (move k (to 2) (duration 3)))"
            )
        )

    def test_a_movement_with_a_from(self):
        accepted(button("(move k (from 0) (to 1) (duration 1))"))

    def test_two_movement_groups(self):
        accepted(
            SCENE
            + "(button b (move k (to 1) (duration 1))) (button d (move k (to 2) (duration 1)))"
        )

    def test_a_point_variable_and_its_x(self):
        # The x and the y of a point are two containers, and a write to the point writes both
        # (Rule target-containers).
        pt = "(point pt [0 0]) "
        compile_error(
            pt
            + button("(at-once (move pt (to [1 1]) (duration 1)) (move pt.x (to 2) (duration 1)))")
        )
        accepted(
            pt + button("(at-once (move pt.y (to 1) (duration 1)) (move pt.x (to 2) (duration 1)))")
        )

    def test_the_x_and_the_points_of_a_polyline(self):
        accepted(button("(at-once (move pl.x (to 3)) (move pl.y (to 3)))"))
        compile_error(button("(at-once (move pl.x (to 3)) (move pl.points (to {[0 0] [2 0]})))"))

    def test_the_pos_and_the_x_of_a_shape(self):
        accepted(
            button("(at-once (move c.pos (to [1 1]) (duration 1)) (move c.r (to 2) (duration 1)))")
        )
        compile_error(
            button("(at-once (move c.pos (to [1 1]) (duration 1)) (move c.x (to 2) (duration 1)))")
        )

    def test_an_attribute_of_a_group_and_that_attribute_of_a_member(self):
        accepted(button("(at-once (move g.r (to 1) (duration 1)) (move c.r (to 2) (duration 1)))"))
        compile_error(
            button("(at-once (move g.r (to 1) (duration 1)) (move a.r (to 2) (duration 1)))")
        )

    def test_the_shift_of_a_group_and_the_x_of_a_member(self):
        accepted(button("(at-once (move g.shift (to [1 1])) (move a.x (to 3)))"))

    def test_a_member_that_starts_before_the_member_before_it_ends(self):
        accepted(
            button(
                "(with-lag (defaults (lag 1)) (move k (to 1) (duration 2))"
                " (move k (to 2) (duration 2)))"
            )
        )
        compile_error(
            button(
                "(with-lag (defaults (lag 0.5)) (move k (to 1) (duration 2))"
                " (move k (to 2) (duration 2)))"
            )
        )

    @examples(30)
    @example(0.0, 1.0)
    @given(st.floats(0, 0.99, allow_nan=False), st.floats(1, 10, allow_nan=False))
    def test_every_lag_below_1_and_every_lag_of_at_least_1(self, below, above):
        two = "(move k (to 1) (duration 1)) (move k (to 2) (duration 1))"
        accepted(button(f"(with-lag (defaults (lag {above!r})) {two})"))
        compile_error(button(f"(with-lag (defaults (lag {below!r})) {two})"))

    def test_a_movement_that_never_ends(self):
        endless = "(in-order (rounds none) (move k (to 1) (duration 1)))"
        accepted(button(f"(at-once {endless} (in-order (wait 5) (move j (to 2) (duration 1))))"))
        compile_error(
            button(f"(at-once {endless} (in-order (wait 5) (move k (to 2) (duration 1))))")
        )


X = "(real x 1) (real y 1) "
CIRCLES = "(scene s (group g (circle a (r 1)) (circle c (r 1)))) "
REALS = "(foreach k 2 (real @'t-{k}' 0)) "


@rule("movements-at-once")
class TestTheCopiesOfAForeach:
    """Each copy of the body of a foreach is a member of the movement group around it."""

    @pytest.mark.parametrize(
        "effect",
        [
            "(at-once (foreach i 2 (move x (to i))))",
            "(at-once (foreach i 2 (let ((j i)) (move x (to j)))))",
            "(at-once (foreach i 2 (foreach j 2 (move x (to j)))))",
            "(at-once (foreach i 1 (foreach j 2 (move x (to j)))))",
            "(at-once (foreach i 2 (in-order (move x (to i)) (wait 1))))",
            "(at-once (foreach i 1 (move x (to i)) (move x (to 2))))",
            "(at-once (move x (to 3)) (foreach i 1 (move x (to i))))",
            "(at-once (foreach i {1 2} (move y (to i)) (move y (to 3))))",
            "(with-lag (defaults (lag 0.5) (duration 1)) (foreach i 2 (move x (to i))))",
            "(in-order (wait 1) (at-once (foreach i 2 (move x (to i)))))",
        ],
    )
    def test_two_copies_that_write_one_container(self, effect):
        compile_error(X + f"(button b {effect})")

    def test_a_spread(self):
        compile_error(CIRCLES + "(button b (at-once (foreach i 2 (move g.r (to 2)))))")

    def test_a_count_known_only_while_drawing(self):
        n = "(int n 1 (>= 0) (<= {})) " + X
        effect = "(button b (at-once (foreach i n (move x (to i)))))"
        compile_error(n.replace("{}", "2") + effect)
        accepted(n.replace("{}", "1") + effect)

    @pytest.mark.parametrize(
        "effect",
        [
            "(in-order (foreach i 2 (move x (to i))))",
            "(at-once (foreach i 1 (move x (to i))))",
            "(at-once (foreach i 0 (move x (to i))) (move x (to 1)))",
            "(at-once (foreach i 1 (move x (to i)) (move y (to i))))",
            "(at-once (foreach i 2 (in-order (wait i) (move x (to 1)))))",
            "(with-lag (defaults (lag 1) (duration 1)) (foreach i 3 (move x (to i))))",
        ],
    )
    def test_copies_that_do_not_write_at_once(self, effect):
        accepted(X + f"(button b {effect})")

    @pytest.mark.parametrize(
        "effect",
        [
            "(at-once (foreach p g.members (move p.r (to 2))))",
            "(at-once (foreach i 2 (move g[i].r (to 2))))",
            "(at-once (foreach k {'a' 'c'} (move @'{k}'.r (to 2))))",
            "(at-once (foreach i 2 (let ((p g[i])) (move p.r (to 2)))))",
            "(at-once (foreach i 2 (move @'t-{i}' (to 2))))",
        ],
    )
    def test_a_container_of_each_copy(self, effect):
        accepted(CIRCLES + REALS + f"(button b {effect})")
