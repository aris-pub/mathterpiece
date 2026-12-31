"""Conformance tests of the rule movements-at-once (docs/spec/concurrency.md)."""

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    SCENE,
    accepted,
    compile_error,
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
        compile_error(button("(at-once (move pl.x (to 3)) (move pl.points (to {[0 0] [2 0]})))"))

    @pytest.mark.parametrize(
        "shape",
        [
            "(polyline sh (points {[0 0] [1 1]}))",
            "(polygon sh (points {[0 0] [1 0] [1 1]}))",
            "(bezier sh (from [0 0]) (to [2 0]) (controls {[1 1]}))",
        ],
    )
    @pytest.mark.parametrize(
        "movements",
        [
            "(move sh.x (to 1)) (move sh.y (to 2))",
            "(move sh.y (to 1)) (move sh.x (to 2))",
            "(move sh.pos (to [1 1])) (move sh.y (to 2))",
        ],
    )
    def test_the_x_and_the_y_of_a_shape_with_a_list_of_points(self, shape, movements):
        # The points of a polyline or a polygon and the controls of a bezier are items of a list,
        # so its x, its y and its pos each stand for that list (Rule target-containers).
        compile_error(f"(scene s {shape}) (button b (at-once {movements}))")

    @pytest.mark.parametrize(
        "shape",
        [
            "(line sh (from [0 0]) (to [2 0]))",
            "(triangle sh (a [0 0]) (b [3 0]) (c [3 3]))",
        ],
    )
    def test_the_x_and_the_y_of_a_line_or_a_triangle(self, shape):
        # The ends of a line and the corners of a triangle are attributes, and the x and the y of
        # a point that an attribute holds are two containers (Rule target-containers).
        accepted(f"(scene s {shape}) (button b (at-once (move sh.x (to 1)) (move sh.y (to 2))))")

    def test_two_items_of_one_list(self):
        # A write to an item puts a new list into the variable, so both write to it (Rule
        # writable-targets).
        xs = "(list[real] xs {1 2 3}) "
        compile_error(xs + button("(at-once (move xs[0] (to 5)) (move xs[1] (to 5)))"))
        compile_error(xs + button("(at-once (move xs[0] (to 5)) (move xs (to {0 0 0})))"))

    @pytest.mark.parametrize(
        "movements",
        [
            "(move ps[0] (to [2 2])) (move ps[1] (to [3 3]))",
            "(move ps[0].x (to 2)) (move ps[1].y (to 3))",
            "(move ps[0].x (to 2)) (move ps[0].y (to 3))",
            "(move ps[0][0] (to 2)) (move ps[1][1] (to 3))",
            "(move ps[1].y (to 2)) (move ps (to {[0 0] [1 1]}))",
        ],
    )
    def test_the_x_and_the_y_of_items_of_one_list(self, movements):
        # An item of a list is not a container, and a write to its x or its y is a write to the
        # variable that holds the list (Rule target-containers).
        ps = "(list[point] ps {[0 0] [1 1]}) "
        compile_error(ps + button(f"(at-once {movements})"))

    def test_an_item_of_the_points_and_the_x_of_a_polyline(self):
        compile_error(button("(at-once (move pl.x (to 3)) (move pl.points[1] (to [2 2])))"))
        compile_error(button("(at-once (move pl.y (to 3)) (move pl.points[0] (to [2 2])))"))

    @pytest.mark.parametrize(
        "movements",
        [
            "(move pl.points[0].x (to 2)) (move pl.points[1].y (to 3))",
            "(move pl.points[0].x (to 2)) (move pl.points[0].y (to 3))",
            "(move pl.x (to 2)) (move pl.points[0].y (to 3))",
            "(move pl.y (to 2)) (move pl.points[1][0] (to 3))",
        ],
    )
    def test_the_x_or_the_y_of_an_item_of_the_points_of_a_polyline(self, movements):
        # A write to the x or the y of an item of the points is a write to the whole points
        # (Rule target-containers).
        compile_error(button(f"(at-once {movements})"))

    def test_the_x_and_the_y_of_an_end_of_a_line(self):
        def line(movements: str) -> str:
            return f"(scene s (line ln (from [0 0]) (to [1 1]))) (button b (at-once {movements}))"

        accepted(line("(move ln.from.x (to 1)) (move ln.from.y (to 1))"))
        accepted(line("(move ln.from[0] (to 1)) (move ln.to.x (to 1))"))
        compile_error(line("(move ln.from.x (to 1)) (move ln.from[0] (to 2))"))
        compile_error(line("(move ln.from.x (to 1)) (move ln.from (to [1 1]))"))
        compile_error(line("(move ln.from.y (to 1)) (move ln.y (to 2))"))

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

    @pytest.mark.parametrize("shape", ["c", "g"])
    def test_the_shift_and_the_shift_x_of_a_shape(self, shape):
        # The shift of a shape stands for its shift-x and its shift-y (Rule target-containers).
        shift = f"(move {shape}.shift (to [1 1]) (duration 1))"
        accepted(button(f"(at-once {shift} (move {shape}.rotate (to 2) (duration 1)))"))
        accepted(button(f"(at-once {shift} (move a.shift-x (to 2) (duration 1)))"))
        for part in ("shift-x", "shift-y"):
            compile_error(button(f"(at-once {shift} (move {shape}.{part} (to 2) (duration 1)))"))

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

    @pytest.mark.parametrize("move", ["ps[i] (to [2 2])", "ps[i].x (to 2)", "ps[i][1] (to 2)"])
    def test_two_copies_that_write_two_items_of_one_list(self, move):
        # Each copy writes to the variable that holds the list (Rule target-containers).
        ps = "(list[point] ps {[0 0] [1 1]}) "
        compile_error(ps + f"(button b (at-once (foreach i 2 (move {move}))))")
        accepted(ps + f"(button b (in-order (foreach i 2 (move {move}))))")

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

    @pytest.mark.parametrize(
        "effect",
        [
            "(at-once (foreach k {'a' 'a'} (move @'{k}'.r (to 2))))",
            "(at-once (move a.r (to 3)) (foreach k {'a' 'c'} (move @'{k}'.r (to 2))))",
            "(at-once (foreach i {1 1} (move @'t-{i}' (to 2))))",
            "(at-once (foreach k {'r' 'r'} (move (. a k) (to 2))))",
            "(at-once (foreach i {0 0} (move g[i].r (to 2))))",
        ],
    )
    def test_two_copies_whose_targets_read_the_name_and_name_one_container(self, effect):
        # A foreach is the same as its copies written out one after the other.
        compile_error(CIRCLES + REALS + f"(button b {effect})")


MEMBERS = "(scene s (group h (group g (circle a (r 1)) (circle e (r 1))))) "


@rule("movements-at-once")
class TestAMemberOfAGroup:
    @pytest.mark.parametrize("first", ["g.a.r", "h.g.a.r", "g[0].r", "g[-2].r", "h[0].a.r", "a.r"])
    @pytest.mark.parametrize("second", ["a.r", "g.a.r", "g[0].r", "g.r"])
    def test_one_member_named_in_two_ways(self, first, second):
        src = MEMBERS + "(button b (at-once (move {} (to 2)) (move {} (to 3))))"
        compile_error(src.format(first, second))
        for other in ("e.r", "g.e.r", "g[1].r", "g.a.x"):
            accepted(src.format(first, other))

    def test_the_x_of_a_member_and_its_pos(self):
        src = MEMBERS + "(button b (at-once (move g.a.{} (to 2)) (move g[0].pos (to [0 0]))))"
        compile_error(src.format("x"))
        accepted(src.format("r"))

    def test_a_shape_of_the_body_of_a_motif(self):
        src = (
            "(motif m () (circle c (r 1)) (circle d (r 1))) (scene s (m q) (m p))"
            " (button b (at-once (move q.c.x (to 2)) (move {} (to 3))))"
        )
        compile_error(src.format("q.c.x"))
        for other in ("q.d.x", "p.c.x", "q.c.y"):
            accepted(src.format(other))

    def test_a_shape_that_a_let_names(self):
        src = MEMBERS + "(let ((q a)) (button b (at-once (move q.r (to 2)) (move {} (to 3)))))"
        compile_error(src.format("g.a.r"))
        accepted(src.format("g.e.r"))

    def test_a_member_chosen_by_the_name_of_a_foreach(self):
        src = (
            MEMBERS
            + "(foreach i 2 (button @'b-{i}' (at-once (move g[i].r (to 2)) (move TARGET (to 3)))))"
        )
        compile_error(src.replace("TARGET", "g[0].r"))
        compile_error(src.replace("TARGET", "g[i].r"))
        accepted(src.replace("TARGET", "g[i].x"))
        accepted(src.replace("TARGET", "g[(- 1 i)].r"))


ANIMATION = "(real k 0) (real j 0) (animation pulse () (move k (to 1) (duration 1))) "


@rule("movements-at-once")
class TestTheBodyOfAnAnimation:
    """(A …) is replaced by the body of A, with each parameter replaced by its argument (Rule
    animation-movements)."""

    def test_a_use_of_an_animation_in_a_group(self):
        compile_error(ANIMATION + "(button b (at-once (pulse) (move k (to 2) (duration 1))))")
        accepted(ANIMATION + "(button b (at-once (pulse) (move j (to 2) (duration 1))))")
        accepted(ANIMATION + "(button b (in-order (pulse) (move k (to 2) (duration 1))))")

    def test_a_movement_named_in_a_group(self):
        src = "(real k 0) (real j 0) (movement m k (to 1) (duration 1)) (button b (at-once m {}))"
        compile_error(src.format("(move k (to 2) (duration 1))"))
        accepted(src.format("(move j (to 2) (duration 1))"))

    def test_a_group_in_the_body_of_an_animation(self):
        two = "(at-once (move k (to 1) (duration 1)) (move {} (to 2) (duration 1)))"
        compile_error("(real k 0) (real j 0) " + f"(animation a () {two.format('k')})")
        accepted("(real k 0) (real j 0) " + f"(animation a () {two.format('j')})")

    @pytest.mark.parametrize("call", ["", "(button b (f))"])
    def test_a_group_in_the_body_of_a_function(self, call):
        # The body of a function is checked once, whether or not anything calls it (Rule
        # check-bodies-once).
        two = "(at-once (move k (to 1) (duration 1)) (move {} (to 2) (duration 1)))"
        compile_error(f"(real k 0) (real j 0) (func[movement] f () {two.format('k')}) {call}")
        accepted(f"(real k 0) (real j 0) (func[movement] f () {two.format('j')}) {call}")

    def test_a_parameter_in_the_body_of_an_animation(self):
        src = (
            "(real k 0) (real j 0) (scene s (circle c (r 1)) (circle e (r 1)))"
            " (animation a ((circle who) (nonneg d 1))"
            " (at-once (move who.r (to 2) (duration d)) (move c.r (to 3) (duration 1))))"
        )
        # The body is checked once, for every circle (Rule check-bodies-once), and who may be c.
        compile_error(src + " (button b (a c))")
        compile_error(src + " (button b (a e))")
        accepted(src.replace("(move c.r", "(move k"))

    @pytest.mark.parametrize("use", ["", "(button b (a 1))"])
    def test_a_duration_that_reads_a_parameter(self, use):
        # The first movement of c.r lasts d seconds, and the second starts at 2 seconds, so the
        # two overlap when d may be above 2.
        src = (
            "(scene s (circle c (r 1))) (animation a (({} d 1))"
            " (at-once (move c.r (to 2) (duration d))"
            " (in-order (wait 2) (move c.r (to 3) (duration 1)))))"
        )
        compile_error(src.format("nonneg") + use)
        accepted(src.format("(real (>= 0) (<= 2))") + use)

    def test_a_duration_that_reads_a_parameter_in_order(self):
        # Each movement starts when the one before it ends, whatever d is.
        accepted(
            "(scene s (circle c (r 1))) (animation a ((nonneg d 1))"
            " (in-order (move c.r (to 2) (duration d)) (move c.r (to 3) (duration d))))"
        )

    def test_a_lag_that_reads_a_parameter(self):
        # With a lag below 1, the second movement of c.r starts before the first ends.
        src = (
            "(scene s (circle c (r 1))) (animation a (({} l 1))"
            " (with-lag (defaults (lag l))"
            " (move c.r (to 2) (duration 1)) (move c.r (to 3) (duration 1))))"
        )
        compile_error(src.format("nonneg"))
        accepted(src.format("(real (>= 1))"))

    def test_a_duration_given_as_an_argument(self):
        src = (
            "(real k 0) (animation a ((nonneg d 1)) (move k (to 1) (duration d)))"
            " (button b (at-once (move k (to 2) (duration %s)) (in-order (wait 2) (a 1))))"
        )
        accepted(src % "1")
        compile_error(src % "3")


@rule("movements-at-once")
class TestTimesThatAreComputed:
    """A duration and a lag count by their values, however the source writes them."""

    @pytest.mark.parametrize(
        ("one", "half", "zero"),
        [
            ("1", "0.5", "0"),
            ("(+ 0.5 0.5)", "(/ 1 2)", "(- 1 1)"),
            ("d", "(/ d 2)", "(- d d)"),
            ("(f 1)", "(f 0.5)", "(f 0)"),
            ("(if (> d 0) 1 9)", "(let ((h 0.5)) h)", "{0 1}[0]"),
        ],
    )
    def test_the_same_verdict_for_the_same_value(self, one, half, zero):
        src = "(real x 0) (real d const@1) (func f ((nonneg q)) q) "

        def b(a: str, c: str) -> str:
            return f"{src}(button b (with-lag (move x (to 1) {a}) (move x (to 2) {c})))"

        compile_error(b(f"(duration {one})", f"(duration {one}) (lag {half})"))
        compile_error(b(f"(duration {one})", f"(duration {one}) (lag {zero})"))
        compile_error(b(f"(duration {zero})", f"(duration {one}) (lag {zero})"))
        accepted(b(f"(duration {one})", f"(duration {one}) (lag {one})"))
        accepted(b(f"(duration {half})", f"(duration {one}) (lag {one})"))

    def test_in_each_copy_of_a_foreach(self):
        copies = (
            "(real x 0) (button b (with-lag (defaults (lag L)) (foreach i 2 (move x (to i) D))))"
        )
        compile_error(copies.replace("L", "0").replace("D", "(duration (+ i 1))"))
        compile_error(copies.replace("L", "1").replace("D", "(duration 1) (lag (/ i 2))"))
        accepted(copies.replace("L", "1").replace("D", "(duration (+ i 1))"))
        accepted(copies.replace("L", "0").replace("D", "(duration 1) (lag (* 2 i))"))


UP = "(animation up ((circle q)) (move q.r (to 2))) "


@rule("movements-at-once")
class TestAnAnimationInAForeach:
    """A use of an animation in a foreach writes to its argument in each copy, as a move does."""

    @pytest.mark.parametrize(
        "movement",
        [
            "(at-once (foreach p g.members (up p)))",
            "(at-once (foreach p {a c} (up p)))",
            "(at-once (foreach i 2 (up g[i])))",
            "(at-once (foreach k {'a' 'c'} (up @'{k}')))",
            "(at-once (foreach k {'a' 'c'} (up (name k))))",
            "(at-once (foreach i 2 (let ((p g[i])) (up p))))",
            "(at-once (foreach p {a c} (twice p)))",
        ],
    )
    def test_copies_that_write_to_different_shapes(self, movement):
        twice = "(animation twice ((circle q)) (in-order (up q) (up q))) "
        accepted(UP + twice + CIRCLES + f"(button b {movement})")

    @pytest.mark.parametrize(
        "movement",
        [
            "(at-once (up a) (up a))",
            "(at-once (foreach i 2 (up a)))",
            "(at-once (foreach k {'a' 'a'} (up @'{k}')))",
            "(at-once (foreach i {0 0} (up g[i])))",
            "(at-once (move a.r (to 3)) (foreach k {'a' 'c'} (up @'{k}')))",
        ],
    )
    def test_copies_that_write_to_one_shape(self, movement):
        compile_error(UP + CIRCLES + f"(button b {movement})")


SHAPES = "(real k 0) (real j 0) (scene s (group g (circle c (r 1)) (circle d (r 1)))) "


@rule("movements-at-once")
class TestACallOfAFunction:
    """A call of a function that evaluates to a movement writes to what the body of the function
    writes to, with each parameter replaced by its argument."""

    F = "(func[movement] f () (move k (to 1) (duration 1))) "
    G = "(func[movement] g2 ((circle w)) (move w.r (to 2) (duration 1))) "

    @pytest.mark.parametrize(
        "group",
        [
            "(at-once (f) {})",
            "(at-once {} (f))",
            "(at-once (in-order (f) (wait 1)) {})",
            "(at-once (if true (f) (wait 1)) {})",
            "(at-once (let ((x 1)) (f)) {})",
            "(at-once ((fn ((real x)) (move k (to x) (duration 1))) 2) {})",
        ],
    )
    def test_a_call_beside_a_move(self, group):
        before = SHAPES + self.F
        compile_error(before + f"(button b {group.format('(move k (to 2) (duration 1))')})")
        accepted(before + f"(button b {group.format('(move j (to 2) (duration 1))')})")
        # The body of a function is checked whether or not anything calls it.
        compile_error(
            before + f"(func[movement] h () {group.format('(move k (to 2) (duration 1))')})"
        )

    def test_calls_in_order(self):
        accepted(SHAPES + self.F + "(button b (in-order (f) (f)))")
        compile_error(SHAPES + self.F + "(button b (with-lag (f) (f)))")

    @pytest.mark.parametrize("body", ["(g2 w)", "(at-once (g2 w))", "(in-order (g2 w) (g2 w))"])
    def test_a_shape_that_is_an_argument(self, body):
        before = SHAPES + self.G + f"(func[movement] h ((circle w)) {body}) "
        accepted(before + "(button b (at-once (h c) (h d)))")
        accepted(before + "(button b (at-once (foreach x g.members (h x))))")
        compile_error(before + "(button b (at-once (h c) (h c)))")
        compile_error(before + "(button b (at-once (h c) (move c.r (to 2))))")
        compile_error(before + "(button b (at-once (foreach i {0 0} (h g[i]))))")

    def test_a_time_that_is_an_argument(self):
        before = SHAPES + "(func[movement] h ((nonneg t)) (move k (to 1) (duration t))) "
        two = "(button b (at-once (h {}) (in-order (wait 2) (move k (to 2)))))"
        accepted(before + two.format(1))
        compile_error(before + two.format(3))

    def test_a_lag_of_the_movement_of_a_function(self):
        before = SHAPES + "(func[movement] h ((nonneg t)) (move k (to 1) (duration 1) (lag t))) "
        two = "(button b (at-once (move k (to 2) (duration 1)) (h {})))"
        accepted(before + two.format(1))
        compile_error(before + two.format("0.5"))

    @pytest.mark.parametrize("given", ["g2", "(fn ((circle y)) (move y.r (to 2) (duration 1)))"])
    def test_a_function_that_is_an_argument(self, given):
        before = (
            SHAPES
            + self.G
            + (
                "(func[movement] both ((func[circle movement] p) (circle v) (circle w))"
                " (at-once (p v) (p w))) "
            )
        )
        accepted(before + f"(button b (both {given} c d))")
        compile_error(before + f"(button b (both {given} c c))")


@rule("movements-at-once")
class TestACallOfAFunctionThatCallsItself:
    N = SHAPES + "(int n 3 (>= 0) (<= 9)) "
    F = "(func[movement] f ((int i) (circle w)) (if (<= i 0) {} {})) "
    ONE = F.format("(move w.r (to 2) (duration 1))", "(f (- i 1) w)")

    @pytest.mark.parametrize("given", ["n", "3"])
    @pytest.mark.parametrize("group", ["(at-once {} {})", "(at-once (in-order {} (wait 1)) {})"])
    def test_a_call_beside_a_movement(self, given, group):
        before = self.N + self.ONE
        call = f"(f {given} c)"
        accepted(before + f"(button b {group.format(call, '(f n d)')})")
        accepted(before + f"(button b {group.format(call, '(move c.x (to 2))')})")
        accepted(before + f"(button b (in-order {call} (f n c)))")
        compile_error(before + f"(button b {group.format(call, '(f n c)')})")
        compile_error(before + f"(button b {group.format(call, '(move c.r (to 2))')})")

    def test_a_shape_that_changes_at_each_step(self):
        last = "(move w.r (to 2) (duration 1))"
        before = self.N + (
            "(func[movement] f ((int i) (circle v) (circle w))"
            f" (if (<= i 0) {last} (f (- i 1) w v))) "
        )
        two = "(button b (at-once (f {} c d) (move c.r (to 2))))"
        # The call with 2 steps writes to d, and with n steps it may write to either.
        accepted(before + two.format(2))
        compile_error(before + two.format(1))
        compile_error(before + two.format("n"))

    def test_the_time_at_which_a_step_writes(self):
        more = "(in-order (move w.x (to i)) (f (- i 1) w))"
        before = self.N + self.F.format("(in-order (wait 1) (move w.r (to 2)))", more)
        two = "(button b (at-once (f n c) (in-order (wait {}) (move c.{} (to 2)))))"
        accepted(before + two.format("0.5", "x"))
        compile_error(before + two.format("0", "x"))
        accepted(before + two.format("0.5", "r"))
        compile_error(before + two.format("1", "r"))

    def test_two_movements_in_the_body_beside_a_call_of_itself(self):
        more = "(at-once (move k (to 1)) (move {} (to 2)) (f (- i 1) w))"
        last = "(move w.r (to 2))"
        accepted(self.N + self.F.format(last, more.format("j")))
        compile_error(self.N + self.F.format(last, more.format("k")))

    def test_a_function_with_many_calls(self):
        two = "(in-order (f (- i 1) w) (f (- i 1) w))"
        before = self.N + self.F.format("(move w.r (to 2))", two)
        accepted(before + "(button b (at-once (f n c) (f n d)))")
