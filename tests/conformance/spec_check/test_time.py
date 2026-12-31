"""Timelines of movements, of movement groups and of plays, worked out by hand from
docs/spec/time.md."""

import pytest

from mathterpiece.errors import CompileError

from ..live import live
from ..support import accepted, compile_error
from ._shared import move, near, rule

REALS = "(real a 0) (real b 0) (real c 0) (real d 0) (bool t false) "


def timeline(src: str, names: str, step: float, count: int, press: str = "go") -> list:
    """The values of some containers at the time 0 of a press, and at each of the next frames."""
    page = live(src)
    page.press(press)
    rows = [page.values(*names.split())]
    for _ in range(count):
        page.wait(step, step)
        rows.append(page.values(*names.split()))
    return [near(row) for row in rows]


def effect(movement: str) -> str:
    return f"{REALS}(button go {movement})"


@rule("movement-value", "movement-arguments")
class TestMovementValue:
    def test_an_ease_that_ends_elsewhere(self):
        src = effect("(move a (to 8) (duration 1) (ease (fn t (* -0.5 t))))")
        assert timeline(src, "a", 0.5, 3) == [[0], [-2], [-4], [-4]]

    def test_the_path_gets_the_eased_progress(self):
        src = effect("""(move a (from 2) (to 4) (duration 1) (ease (fn t (* t t)))
          (path (fn (x y u) (+ (* 100 x) (* 10 y) u))))""")
        assert timeline(src, "a", 0.5, 2) == [[240], [240.25], [241]]

    def test_no_to_holds_the_value_at_the_start(self):
        src = effect("(in-order (jump a 7) (move a (duration 1)))")
        page = live(src + "(button low (jump a 1) (priority 1))")
        page.press("go")
        page.wait(0.5, 0.25)
        page.press("low")
        page.wait(0.5, 0.25)
        assert page["a"] == 7

    def test_a_container_whose_movement_has_ended(self):
        src = effect("(at-once (move a (to 1) (duration 0.5)) (move b (to 1) (duration 2)))")
        page = live(src)
        page.press("go")
        page.wait(0.5, 0.25)
        page["a"] = 9
        page.wait(0.5, 0.25)
        assert page.values("a", "b") == near([9, 0.5])

    def test_the_next_movement_starts_at_the_value_that_was_kept(self):
        src = """(real k 0 (<= 3)) (real j 6) (button go (in-order (move k (to j) (duration 1))
          (move k (to 0) (duration 1))))"""
        assert timeline(src, "k", 0.25, 6) == [[0], [1.5], [3], [3], [3], [2.25], [1.5]]


@rule("writer-time", "ends-read-at-start")
class TestLateFrames:
    def test_a_start_between_two_frames(self):
        src = effect("(in-order (move a (to 1) (duration 0.25)) (move a (to 3) (duration 1)))")
        assert timeline(src, "a", 0.75, 2) == [[0], [2], [3]]

    def test_the_end_is_the_value_for_the_time_of_the_start(self):
        src = effect("(with-lag (move a (to 1) (duration 1)) (move b (to a) (duration 1)))")
        # b starts at 0.5 and moves to the 0.5 of that time, not to the 0.8 of the frame.
        assert timeline(src, "a b", 0.8, 2) == [[0, 0], [0.8, 0.15], [1, 0.5]]

    def test_a_bound_container_is_read_for_the_time_of_the_start(self):
        src = REALS + "(real j (* 10 a)) "
        src += "(button go (with-lag (move a (to 1) (duration 1)) (jump b j)))"
        assert timeline(src, "a b", 0.8, 2) == [[0, 0], [0.8, 5], [1, 5]]

    def test_many_rounds_in_one_frame(self):
        src = effect("""(in-order (rounds none) (move a (to (+ a 1)) (duration 0.25))
          (jump b (+ b 1)) (wait 0.25))""")
        # The rounds start at 0, 0.5, 1 and so on. The fifth is halfway through its move at 2.125.
        assert timeline(src, "a b", 2.125, 1) == [[0, 0], [4.5, 4]]

    def test_a_whole_effect_in_one_frame(self):
        src = effect("""(in-order (rounds 2) (move a (to (+ a 1)) (duration 0.5))
          (move b (to (* 10 a)) (duration 0.5)) (at-once (jump c (+ c b)) (jump a (+ a 5))))""")
        # Round 1: a 1, b 10, then c 10 and a 6. Round 2: a 7, b 70, then c 80 and a 12.
        assert timeline(src, "a b c", 9, 1) == [[0, 0, 0], [12, 70, 80]]


@rule("absent-target")
class TestAbsentTarget:
    def test_each_start_is_checked_on_its_own(self):
        page = live("""(bool on false) (scene s (circle|none c (r 1)) (exists-when c on))
        (canvas v s) (toggle t on)
        (button go (in-order (rounds 2) (move c.r (to (or? (+ c.r 2) 9)) (duration 1))))""")
        page.press("go")
        page.wait(0.5, 0.25)
        page.press("t", "box")
        page.wait(0.25, 0.25)
        assert page["c.r"] == 1
        # The second round starts at 1, with a shape that exists, and moves c.r from 1 to 3.
        page.wait(0.75, 0.25)
        assert page["c.r"] == near(2)
        page.wait(0.5, 0.25)
        assert page["c.r"] == near(3)

    def test_a_group_around_the_shape_that_does_not_exist(self):
        page = live("""(bool on false) (scene s (group|none g (circle c (r 1))) (exists-when g on))
        (canvas v s) (toggle t on) (button go (move c.r (to 3) (duration 1)))""")
        page.press("go")
        page.wait(0.5, 0.25)
        page.press("t", "box")
        page.wait(1, 0.25)
        assert page["c.r"] == 1


@rule("group-target-start")
class TestGroupTargetStart:
    SCENE = "(scene s (group g (group h (rect q) (group i (circle a (r 4)))) (circle e (r 0)))) "

    def test_the_first_shape_drawn_is_in_a_group_in_a_group(self):
        src = self.SCENE + "(button go (move g.r (to 0) (duration 1)))"
        assert timeline(src, "a.r e.r", 0.5, 2) == [[4, 4], [2, 2], [0, 0]]

    def test_with_no_to(self):
        src = self.SCENE + "(button go (move g.r (duration 1)))"
        assert timeline(src, "a.r e.r", 0.5, 2) == [[4, 4], [4, 4], [4, 4]]


@rule("list-ends")
class TestListEnds:
    def test_points_and_the_empty_list(self):
        page = live("""(scene s (polyline p (points {[0 0] [1 0]})))
        (button go (in-order (move p.points (to {[0 0]}) (duration 1))
          (move p.points (to {[2 4]}) (duration 1)) (move p.points (to {}) (duration 1))))""")
        page.press("go")
        assert page["p.points"] == [[0, 0]]
        page.wait(1.5, 0.25)
        assert page["p.points"] == [near([1, 2])]
        page.wait(0.5, 0.25)
        assert page["p.points"] == []


GROUP = "(scene s (circle z) (group g (circle a) (circle e (r 1)))) "
RED = "(button go (move g.fill (to #'red') (duration 1))) "


@rule("none-ends")
class TestNoneEnds:
    def test_a_member_that_another_writer_makes_none(self):
        compile_error(GROUP + RED + "(button x (jump e.fill none))")
        accepted(GROUP + RED + "(button x (jump z.fill none))")

    def test_a_member_with_no_arguments_that_another_writer_makes_none(self):
        compile_error(GROUP + RED + "(button x (jump a.fill none))")

    @pytest.mark.parametrize("other", ["(rect q (x 1))", "(line q (to [1 1]))", "(text q 'x')"])
    def test_a_member_that_has_no_such_attribute(self, other):
        src = f"(scene s (group g {other} (circle a (r 1)) (circle e (r 2)))) "
        try:
            page = live(src + "(button go (move g.r (to 3) (duration 1)))")
        except CompileError as error:
            pytest.fail(str(error))
        page.press("go")
        page.wait(0.5, 0.25)
        assert page.values("a.r", "e.r") == near([2, 2])

    def test_a_default_around_a_shape_declared_with_a_motif(self):
        # The stroke of a circle is none by default, and the defaults set it here.
        src = "(motif m () (circle p) (rect u (stroke none))) (scene s (group g {} (m d))) "
        src += "(button go (move d.p.stroke (to #'blue') (duration 1)))"
        accepted(src.format("(defaults (stroke #'red'))"))
        compile_error(src.format("(defaults (stroke none))"))
        compile_error(src.format("(defaults (opacity 1))"))
        compile_error(src.format("(defaults (stroke #'red'))").replace("move d.p", "move d.u"))

    def test_a_spread_that_another_writer_makes_none(self):
        src = GROUP + "(button go (move e.fill (to #'red') (duration 1))) "
        compile_error(src + "(button x (jump g.fill none))")


@rule("lag-starts")
class TestLagStarts:
    def test_a_lag_counts_from_the_member_before_and_not_from_the_first_end(self):
        src = effect("""(in-order (with-lag (move a (to 1) (duration 4))
          (move b (to 1) (duration 1) (lag 0.25)) (move c (to 1) (lag 1))) (jump d 1))""")
        # a 0 to 4, b 1 to 2, c at 2, and d when the last of them has ended.
        assert timeline(src, "a b c d", 1, 4) == [
            [0, 0, 0, 0],
            [0.25, 0, 0, 0],
            [0.5, 1, 1, 0],
            [0.75, 1, 1, 0],
            [1, 1, 1, 1],
        ]

    def test_the_lag_of_a_group_in_a_group(self):
        src = effect("""(in-order (move a (to 1) (duration 2)) (at-once (lag 0.5)
          (move b (to 1) (duration 1)) (move c (to 1) (duration 3))) (jump d 1))""")
        # b 1 to 2, c 1 to 4, d at 4.
        assert timeline(src, "a b c d", 1, 4) == [
            [0, 0, 0, 0],
            [0.5, 0, 0, 0],
            [1, 1, 1 / 3, 0],
            [1, 1, 2 / 3, 0],
            [1, 1, 1, 1],
        ]

    def test_a_member_after_one_that_never_starts(self):
        src = effect("""(in-order (with-lag (in-order (rounds none) (jump a (+ a 1)) (wait 1))
          (move b (to 1) (lag 0.25)) (move c (to 1) (lag 0))) (jump d 1))""")
        assert timeline(src, "a b c d", 1, 2) == [[1, 0, 0, 0], [2, 0, 0, 0], [3, 0, 0, 0]]

    def test_the_lag_of_a_named_movement(self):
        src = REALS + "(movement m b (to 1) (duration 1) (lag 0.25)) "
        src += "(button go (in-order (move a (to 1) (duration 1)) m (jump c 1)))"
        assert timeline(src, "a b c", 0.75, 2) == [[0, 0, 0], [0.75, 0.5, 0], [1, 1, 1]]


@rule("movement-defaults")
class TestMovementDefaults:
    def test_the_defaults_reach_a_movement_with_a_from(self):
        src = effect("(in-order (defaults (duration 2)) (move a (from 5) (to 1)) (jump b 1))")
        assert timeline(src, "a b", 1, 2) == [[5, 0], [3, 0], [1, 1]]

    def test_the_defaults_do_not_reach_a_jump_and_a_movement_written_as_a_group(self):
        src = "(in-order (defaults (duration 2)) (in-order (jump a 5) (move a (to 1))) (jump b 1))"
        assert timeline(effect(src), "a b", 1, 1) == [[1, 1], [1, 1]]


@rule("start-order", "ends-read-at-start")
class TestStartOrder:
    def test_a_member_with_a_lag_below_1_starts_together_at_the_same_instant(self):
        assert timeline(effect("(with-lag (jump a 5) (jump b a))"), "a b", 1, 1) == [[5, 0]] * 2

    @pytest.mark.parametrize(
        "movement",
        [
            "(at-once (in-order (jump a 1) (jump b c)) (jump c 5))",
            "(at-once (jump c 5) (in-order (jump a 1) (jump b c)))",
        ],
    )
    def test_a_movement_of_a_higher_rank_starts_after_one_of_a_lower_rank(self, movement):
        # (jump a 1) and (jump c 5) have the rank 0, and (jump b c) the rank 1.
        assert timeline(effect(movement), "a b c", 1, 0) == [[1, 5, 5]]

    def test_the_rank_of_a_third_member(self):
        # (jump a 5) and (jump b 1) have the rank 0, and the third member the rank 1.
        src = effect("(with-lag (jump a 5) (jump b 1) (move c (to a) (lag 1)))")
        assert timeline(src, "a b c", 1, 0) == [[5, 1, 5]]

    def test_two_chains_side_by_side(self):
        # x is written by the first of each chain, and read by the second.
        src = effect(
            "(at-once (in-order (jump a 1) (jump b c)) (in-order (jump c 2) (jump t (= a 1))))"
        )
        assert timeline(src, "a b c t", 1, 0) == [[1, 2, 2, True]]


@rule("movements-at-once")
class TestMovementsAtOnce:
    def test_a_jump_at_the_end_of_a_movement_of_another_member(self):
        # The movement starts before the jump, so the jump at 1 comes after its last write.
        for first, second in (("{0}", "{1}"), ("{1}", "{0}")):
            src = effect(f"(at-once {first} {second})").replace(
                "{0}", "(in-order (wait 1) (jump a 0))"
            )
            src = src.replace("{1}", "(move a (to 1) (duration 1))")
            assert timeline(src, "a", 0.5, 3) == [[0], [0.5], [0], [0]]

    def test_the_first_and_the_third_member_start_together(self):
        compile_error(effect("(with-lag (jump a 5) (jump b 1) (move a (to 7) (lag 1)))"))
        compile_error(effect("(in-order (jump a 5) (move b (to 1) (lag 0)) (jump a 7))"))
        accepted(effect("(in-order (jump a 5) (jump b 1) (jump a 7))"))
        accepted(effect("(in-order (move a (to 5) (lag 0)) (jump b 1) (jump a 7))"))
        # The second member lasts, so the third one starts at a later instant.
        accepted(effect("(in-order (jump a 5) (move b (to 1) (duration 1) (lag 0)) (jump a 7))"))

    def test_rounds_that_meet_a_movement_of_another_member(self):
        src = "(at-once (in-order (rounds 3) (move a (to 1) (duration 1)) (wait 1)) {})"
        compile_error(effect(src.format("(in-order (wait 4.5) (move a (to 2) (duration 0.2)))")))
        accepted(effect(src.format("(in-order (wait 3.5) (move a (to 2) (duration 0.2)))")))

    @pytest.mark.parametrize("attribute, value", [("r", "2"), ("opacity", "0"), ("fill", "none")])
    def test_a_spread_and_a_member_with_an_argument(self, attribute, value):
        two = f"(at-once (jump g.{attribute} {value}) (jump e.{attribute} {value}))"
        compile_error(f"{GROUP} (button go {two})")

    @pytest.mark.parametrize(
        "members",
        ["(circle a)", "(circle a) (circle e (r 1))", "(group h (circle a))", "(rect q) (rect a)"],
    )
    def test_a_spread_and_a_member_with_no_arguments(self, members):
        src = f"(scene s (group g {members})) "
        compile_error(src + "(button go (at-once (jump g.opacity 0) (jump a.opacity 1)))")

    @pytest.mark.parametrize("group", ["{}", "(group g {})"])
    def test_a_shape_declared_with_a_motif_and_a_shape_of_its_body(self, group):
        src = "(motif m () (circle p (r 1)) (rect u (width 1))) (scene s "
        src += group.format("(m q (x 1))") + ") "
        whole = "g" if "g" in group else "q"
        two = f"(at-once (jump {whole}.opacity 0) (jump q.p.opacity 1))"
        compile_error(src + f"(button go {two})")

    def test_a_motif_in_a_motif_and_two_shapes_of_one_motif(self):
        src = "(motif m () (circle p) (group h (rect u))) (motif n () (m i) (m j)) "
        src += "(scene s (n q) (n w)) (button go (at-once (jump {} 0) (jump {} 1)))"
        for first, second in (("q", "q.i"), ("q", "q.j.p"), ("q.i", "q.i.p"), ("q.i.p", "q.i.p")):
            compile_error(src.format(f"{first}.opacity", f"{second}.opacity"))
        for first, second in (("q.i", "q.j"), ("q.i.p", "q.j.p"), ("q", "w.i.p"), ("q.i", "w.i")):
            accepted(src.format(f"{first}.opacity", f"{second}.opacity"))


@rule("movements-at-once", "movement-names", "animation-movements")
class TestTheLagOfAMemberWithAName:
    @pytest.mark.parametrize("member", ["late", "(an)", "(an2 0.5)", "(if t late late)"])
    def test_a_lag_of_its_own(self, member):
        src = REALS + "(movement late {0} (to 2) (duration 1) (lag 0.5)) "
        src += "(animation an () (move {0} (to 2) (duration 1) (lag 0.5))) "
        src += "(animation an2 ((nonneg q)) (move {0} (to 2) (duration 1) (lag q))) "
        src += f"(button go (in-order (move a (to 1) (duration 1)) {member}))"
        compile_error(src.format("a"))
        assert timeline(src.format("b"), "a b", 0.75, 2) == [[0, 0], [0.75, 0.5], [1, 2]]


@rule("known-durations")
class TestKnownDurations:
    @pytest.mark.parametrize("rounds", ["n", "(if t 1 2)"])
    def test_the_rounds(self, rounds):
        compile_error(
            f"(bool t false) (int n 2 (>= 1)) (button go (in-order (rounds {rounds}) (wait 1)))"
        )

    def test_two_branches_of_two_lags(self):
        compile_error(
            effect("(in-order (wait 1) (if t (move a (to 1) (lag 1)) (move a (to 1) (lag 2))))")
        )
        compile_error(effect("(in-order (wait 1) (if t (move a (to 1) (lag 0)) (move a (to 1))))"))
        accepted(effect("(in-order (wait 1) (if t (move a (to 1) (lag 1)) (move a (to 1))))"))
        # A movement that is no member of a group has no lag that counts.
        accepted(effect("(if t (move a (to 1) (lag 1)) (move a (to 1) (lag 2)))"))


@rule("with-lag-signature")
class TestMembersEvaluatedAtTheirStart:
    def test_a_condition_that_an_earlier_member_changes(self):
        src = effect("(in-order (jump t true) (when t (jump a 1)) (when (not t) (jump b 1)))")
        assert timeline(src, "a b", 1, 1) == [[1, 0], [1, 0]]


@rule("animation-movements")
class TestAnimations:
    AN = "(animation an ((real x 7) (real y)) "
    AN += "(move a (to (+ (* 10 b) x y)) (duration 1)) (jump c x)) "

    def run(self, movement: str, count: int) -> list:
        src = REALS.replace("(real b 0)", "(real b 2)") + self.AN + f"(button go {movement})"
        return timeline(src, "a b c d", 1, count)[-1]

    def test_the_default_of_the_parameter_and_of_its_type(self):
        assert self.run("(an)", 1) == [27, 2, 7, 0]

    def test_a_name_in_the_body_keeps_its_meaning_where_the_animation_is_used(self):
        assert self.run("(let ((b 5)) (an b 1))", 1) == [26, 2, 5, 0]

    def test_an_argument_is_evaluated_where_its_parameter_is_written(self):
        # The jump of c reads d after 1 second, and the move of a reads it at the start.
        button = "(button go (at-once (an d) (in-order (wait 0.5) (jump d 4))))"
        src = REALS.replace("(real b 0)", "(real b 2)") + self.AN + button
        assert timeline(src, "a c", 1, 1)[-1] == [20, 4]


@rule("animation-parameters", "writable-targets")
class TestAnimationParameters:
    def test_a_parameter_that_is_a_number(self):
        compile_error("(real k 0) (animation an ((real x)) (jump x 1)) (button go (an k))")

    def test_the_x_of_a_parameter_that_is_a_point(self):
        compile_error("(point p [0 0]) (animation an ((point x)) (jump x.x 1)) (button go (an p))")

    @pytest.mark.parametrize(
        "declared, parameter, movement",
        [
            ("(list[real] p {1 2})", "(list[real] x)", "(jump x[0] 1)"),
            ("(list[point] p {[1 2]})", "(list[point] x)", "(jump x[0].y 1)"),
            ("(color p #'red')", "(color x)", "(jump x.r 1)"),
            ("(complex p 1i)", "(complex x)", "(in-order (wait 1) (jump x.re 1))"),
            ("(point p [0 0])", "(point x)", "(jump x[1] 1)"),
        ],
    )
    def test_a_part_of_a_parameter(self, declared, parameter, movement):
        src = f"{declared} (animation an ({parameter}) {movement})"
        compile_error(src)
        compile_error(src + " (button go (an p))")

    def test_an_attribute_of_a_shape_that_is_the_argument(self):
        page = live("""(scene s (circle c) (rect d)) (animation an ((circle|rect w))
        (at-once (jump w.pos.x 3) (jump w.opacity 0))) (button go (in-order (an c) (an d)))""")
        page.press("go")
        assert page.values("c.x", "d.x", "c.opacity") == [3, 3, 0]


@rule("seed-parameters")
class TestSeedParameters:
    ROLL = "(import rand next-seed rand) (rand-seed sd 3) (int n 2) (bool t false) "
    ROLL += "(animation roll ((rand-seed z)) (jump z (next-seed z))) "

    @pytest.mark.parametrize("argument", ["n", "(+ sd 1)", "(if t sd sd)", "3"])
    def test_an_argument_that_is_no_name_of_a_seed(self, argument):
        compile_error(self.ROLL + f"(button go (roll {argument}))")

    def test_a_seed_through_two_animations(self):
        page = live(
            self.ROLL + "(real v (rand 0 1 (seed sd))) (animation two ((rand-seed q)) (roll q))"
            "(button go (two sd))"
        )
        before = page.values("sd", "v")
        page.press("go")
        after = page.values("sd", "v")
        assert before[0] != after[0] and before[1] != after[1]


def play(*steps: str, more: str = "", head: str = "play") -> str:
    scene = "(scene s (circle o) (line ln) (polyline pl (points {[0 0] [2 0]})))"
    scene += " (point q [0 0]) (list[real] xs {0 0})"
    return f"{REALS}{scene} ({head} p (in-order {' '.join(steps)}) {more})"


@rule("step-states", "step-read")
class TestStates:
    def states(self, page) -> list:
        return page.values("p.step", "p.playing")

    def test_a_first_step_that_writes_nothing(self):
        # State 1 holds no value, so the containers match it, and a press plays step 2 at once.
        page = live(play("(wait 1)", move("a", "1")))
        assert page["p.step"] == 1
        page.press("p")
        page.wait(0.5, 0.25)
        assert page.values("a", "p.step") == near([0.5, 2])

    def test_a_to_that_reads_its_own_target(self):
        # State 2 holds a + 1 for a, which a never matches.
        page = live(play(move("a", "(+ a 1)"), move("a", "(+ a 1)"), head="stepper"))
        page.press("p", "dot-2")
        assert page["a"] == 1
        page.wait(1, 0.25)
        assert page["a"] == near(2)
        assert self.states(page) == [0, False]

    def test_a_state_after_the_conditions_of_the_container(self):
        page = live("(real k 0 (<= 1)) (real j 5) " + play(move("k", "j"), move("a", "1")))
        page.press("p")
        page.wait(2, 0.25)
        assert self.states(page) == [2, False]

    def test_a_movement_with_no_to_sets_no_value(self):
        page = live(play(move("a", "1"), "(move a (duration 1))"))
        page["a"] = 1
        assert page["p.step"] == 2
        page["a"] = 5
        assert page["p.step"] == 0

    @pytest.mark.parametrize("first, second", [("g.r", "z.r"), ("z.r", "g.r")])
    def test_a_spread_and_a_member(self, first, second):
        src = "(real k 0) (scene s (group g (circle z) (circle y))) "
        page = live(src + f"(play p (in-order {move(first, '2')} {move(second, '5')}))")
        page.press("p")
        page.wait(2, 0.25)
        assert self.states(page) == [2, False]

    @pytest.mark.parametrize(
        "steps",
        [
            (move("o.pos", "[1 1]"), move("o.x", "5")),
            (move("o.x", "1"), move("o.pos", "[5 5]")),
            (move("o.shift", "[1 1]"), move("o.shift-y", "5")),
            (move("q", "[1 1]"), move("q.x", "5")),
            (move("q.y", "1"), move("q", "[5 5]")),
            (move("q[-2]", "1"), move("q", "[5 5]")),
            (move("ln.from", "[1 1]"), move("ln.from.y", "5")),
            (move("ln.pos", "[1 1]"), move("ln.x", "5")),
            (move("xs[0]", "1"), move("xs", "{5 6}")),
            (move("pl.x", "3"), move("pl.points", "{[0 0] [0 1]}")),
        ],
    )
    def test_a_point_and_one_coordinate_of_it(self, steps):
        page = live(play(*steps))
        page.press("p")
        page.wait(2.5, 0.25)
        assert self.states(page) == [2, False]

    def test_the_last_movement_to_start_sets_the_value(self):
        steps = (move("o.x", "1"), move("o.pos", "[5 5]"), move("o.x", "9"), move("a", "1"))
        page = live(play(*steps, head="stepper"))
        page.press("p", "dot-4")
        assert page["o.pos"] == [9, 5]


@rule("play-rest")
class TestPlayRest:
    def test_no_rest_between_two_rounds(self):
        src = f"""{REALS}(play p (in-order (rounds 2) {move("a", "(+ a 1)")} {move("b", "(+ b 1)")})
          (rest 0.5))"""
        # a 0 to 1, b 1.5 to 2.5, and in the second round a 2.5 to 3.5, b 4 to 5.
        page = live(src)
        page.press("p")
        page.wait(3, 0.25)
        assert page.values("a", "b", "p.step") == near([1.5, 1, 1])
        page.wait(1.5, 0.25)
        assert page.values("a", "b", "p.step") == near([2, 1.5, 2])
        page.wait(0.5, 0.25)
        assert page.values("b", "p.playing") == [near(2), False]

    def test_a_pause_in_the_rest(self):
        page = live(play(move("a", "1"), move("b", "1"), more="(rest 1)"))
        page.press("p")
        page.wait(1.5, 0.25)
        page.press("p")
        page.wait(5, 0.25)
        assert page.values("p.step", "p.playing") == [1, False]
        page.press("p")
        page.wait(0.25, 0.25)
        assert page.values("b", "p.step") == [0, 1]
        page.wait(0.75, 0.25)
        assert page.values("b", "p.step") == near([0.5, 2])


@rule("play-pause", "play-button")
class TestPlayPause:
    def test_a_write_of_a_lower_priority_ends_a_pause(self):
        # A paused play owns nothing, so no priority keeps the write out.
        page = live(play(move("a", "1"), move("b", "1")) + "(button low (jump a 7) (priority 1))")
        page.press("p")
        page.wait(0.5, 0.25)
        page.press("low")
        assert page["a"] == near(0.5)
        page.press("p")
        page.press("low")
        assert page.values("a", "p.step") == [7, 0]

    def test_a_pause_at_the_end_of_a_step(self):
        page = live(play(move("a", "1"), move("b", "1")))
        page.press("p")
        page.wait(1, 0.25)
        assert page["p.step"] == 2
        page.press("p")
        assert page["p.step"] == 1
        page.press("p")
        page.wait(0.5, 0.25)
        assert page.values("a", "b", "p.step") == near([1, 0.5, 2])

    def test_a_pause_in_the_second_round(self):
        steps = f"(move a (from 0) (to 1) (duration 1)) {move('b', '(+ b 1)')}"
        page = live(f"{REALS}(play p (in-order (rounds 2) {steps}))")
        page.press("p")
        page.wait(2.5, 0.25)
        page.press("p")
        assert page.values("a", "b", "p.step") == near([0.5, 1, 1])
        page.press("p")
        page.wait(1.5, 0.25)
        assert page.values("a", "b", "p.playing") == [near(1), near(2), False]


@rule("stepper-inputs")
class TestStepperInputs:
    THREE = (move("a", "1", 0), move("a", "2", 0), move("a", "3", 0))

    def test_steps_of_no_duration(self):
        page = live(play(*self.THREE, head="stepper"))
        page.press("p", "dot-2")
        page.wait(0.1, 0.05)
        assert page.values("a", "p.step") == [2, 2]
        # Less than 300 ms after step 2 started, back is a press of dot-1.
        page.press("p", "back")
        page.wait(0.1, 0.05)
        assert page.values("a", "p.step") == [1, 1]
        page.press("p", "next")
        page.wait(0.4, 0.05)
        # Now it is a press of dot-2.
        page.press("p", "back")
        page.wait(0.1, 0.05)
        assert page.values("a", "p.step") == [2, 2]

    def test_next_in_the_middle_of_a_step(self):
        page = live(play(move("a", "1"), move("b", "1"), head="stepper"))
        page.press("p", "next")
        page.wait(0.25, 0.25)
        page.press("p", "next")
        page.wait(0.5, 0.25)
        assert page.values("a", "b", "p.step") == near([1, 0.5, 2])

    def test_a_state_that_a_writer_of_a_higher_priority_rejects(self):
        hold = f"(button hold {move('a', '7', 5)} (priority 800))"
        page = live(play(move("a", "1"), move("b", "1"), head="stepper") + hold)
        page.press("hold")
        page.wait(1, 0.25)
        page.press("p", "dot-2")
        assert page["a"] == near(1.4)
        page.wait(1, 0.25)
        assert page.values("a", "b") == near([2.8, 1])


@rule("movement-duration")
class TestMovementDuration:
    @pytest.mark.parametrize(
        "movement, seconds",
        [
            ("(with-lag (wait 1) (wait 1) (wait 1))", 2),
            ("(with-lag (wait 10) (wait 1 LAG0))", 10),
            ("(with-lag (rounds 3) (wait 1) (wait 1))", 4.5),
            ("(in-order (defaults (duration 3)) grow grow)", 6),
            ("(in-order (defaults (duration 3)) grow (wait 1))", 4),
            ("(in-order (rounds 2) (at-once (rounds none) (wait 1)))", None),
            ("(in-order (wait 1) (move none (duration 1) (lag 3)))", 4),
            ("(at-once)", 0),
            ("(in-order (defaults (duration 3)) late (wait 1))", 4),
            ("(in-order (wait 1) late)", 1),
            ("(in-order (wait 2) late (wait 3))", 4),
            ("(in-order (defaults (duration 3)) (if t grow (move b (to 1))))", 3),
            ("(in-order (defaults (duration 3)) (if t grow (move b (to 1) (duration 3))))", 3),
            ("(in-order (defaults (duration 3)) (let ((q 1)) (at-once grow)))", 0),
        ],
    )
    def test_the_duration_of_a_group(self, movement, seconds):
        movement = movement.replace("(wait 1 LAG0)", "(move none (duration 1) (lag 0))")
        named = "(movement grow a (to 2)) (movement late c (to 2) (lag 0.5))"
        src = f"{REALS}{named} (real|none e (. {movement} 'duration')) "
        page = live(src + "(real f grow.duration)")
        assert page.values("e", "f") == [seconds, 0]

    def test_the_rounds_of_a_group_whose_defaults_set_the_duration(self):
        # Each round lasts 1 second, by the defaults, so the group may repeat.
        group = "(in-order (rounds 2) (defaults (duration 1)) grow (jump a 0))"
        try:
            page = live(f"{REALS}(movement grow a (to 2)) (button go {group})")
        except CompileError as error:
            pytest.fail(str(error))
        page.press("go")
        page.wait(1.5, 0.25)
        assert page["a"] == near(1)


@rule("known-durations")
class TestTwoBranchesOfAnIf:
    def test_the_duration_that_the_group_gives(self):
        named = "(movement grow a (to 2))"
        group = "(button go (in-order (defaults (duration 3)) (if t {} {})))"
        accepted(REALS + named + group.format("grow", "(move b (to 1) (duration 3))"))
        compile_error(REALS + named + group.format("grow", "(jump b 1)"))
        compile_error(REALS + named + group.format("(jump b 1)", "(move b (to 1))"))
        inside = group.format("(at-once grow)", "(jump b 1)")
        accepted(REALS + named + inside)


@rule("play-labels")
class TestPlayLabels:
    def test_a_label_known_only_while_drawing(self):
        labels = "(buttons true) (labels 'one' f'{a}')"
        compile_error(play(move("b", "1"), move("b", "2"), more=labels))
