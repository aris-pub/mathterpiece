"""Conformance tests of the rule check-bodies-once (docs/spec/compiler-runtime.md)."""

from ._shared import (
    RAND,
    REJECTION,
    accepted,
    compile_error,
    in_folder,
    mtpc,
    obj,
    pytest,
    rule,
)


@rule("check-bodies-once")
class TestProveBodiesOnce:
    def test_a_motif_body_is_proved_for_every_value_of_its_parameters(self):
        compile_error("(motif dot ((real k)) (circle_ (r (/ 1 k))))")

    def test_a_constraint_leaves_out_the_other_values(self):
        accepted("(motif dot ((real k 1 (>= 1))) (circle_ (r (/ 1 k))))")

    def test_a_function_body_is_proved_with_no_call(self):
        compile_error("(func[real] f ((real x)) (/ 1 x))")

    def test_an_imported_motif_is_proved_in_its_file(self, tmp_path):
        lib = {"lib.mtp": "(motif dot ((real k)) (circle_ (r (/ 1 k))))\n"}
        with pytest.raises(REJECTION):
            in_folder(tmp_path, lib, "(import lib)\n")

    def test_a_foreach_body_is_proved_once_for_its_range(self):
        d = mtpc("(scene s (foreach i 3 (circle @'c{i}' (r (or? (/ 1 i) 1)))))")
        assert obj(d, "c0")["attrs"]["r"]["free"] == 1

    def test_a_foreach_body_that_is_safe_for_only_some_copies_is_an_error(self):
        compile_error("(scene s (foreach i 3 (circle_ (r (/ 1 i)))))")
        accepted("(scene s (foreach i (range 1 4) (circle_ (r (/ 1 i)))))")

    @pytest.mark.parametrize(
        "item",
        [
            "(dot @'d{i}' (k (/ 1 i)))",
            "(dot @'d{i}' (k 'a'))",
            "(dot @'d{i}' (j 1))",
            "(dot @'d{i}' (pos [(rand 2 (- 1 i)) 0]))",
            "(real @'v{i}' i (>= 1))",
            "(real @'v{i}' 'a')",
        ],
    )
    def test_a_declaration_with_a_name_built_in_each_copy_is_checked(self, item):
        dot = RAND + "(rand-seed rs 1) (motif dot ((real k 1)) (circle_ (r 1))) "
        compile_error(dot + f"(scene s (foreach i 3 {item}))")

    def test_the_names_of_the_copies_do_not_make_a_call_known(self):
        down = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1))))) "
        # Copy 0 calls (down 255), which is within the limit, but i ranges over 0 and 1.
        compile_error(down + "(foreach i 2 (int @'v{i}' (down (- 256 i))))")
        accepted(down + "(foreach i 2 (int @'v{i}' (down (- 255 i))))")


BODY_SCENE = "(real k 1 (>= 0)) (scene s (circle c (r (+ k 1)) (fill #'blue')) (circle e (r 1)))\n"


@rule("check-bodies-once")
class TestTheMovementsOfABody:
    # An animation is checked once, as a function is, and not again at each use.

    def test_a_to_that_may_be_none_in_an_animation_that_is_played(self):
        play = (
            "(animation a (({} to-c)) (move c.fill (to to-c) (duration 1))) (button b (a #'red'))"
        )
        compile_error(BODY_SCENE + play.format("color|none"))
        accepted(BODY_SCENE + play.format("color"))

    def test_a_target_that_is_not_free_in_a_function(self):
        grow = "(func[movement] grow () (move {}.r (to 3) (duration 1))) (button b (grow))"
        compile_error(BODY_SCENE + grow.format("c"))
        accepted(BODY_SCENE + grow.format("e"))

    def test_a_duration_in_an_animation_that_nothing_plays(self):
        a = "(animation a (({} d 1)) (move c.fill (to #'red') (duration d)))"
        compile_error(BODY_SCENE + a.format("real"))
        compile_error(BODY_SCENE + a.format("real") + "(button b (a 2))")
        accepted(BODY_SCENE + a.format("nonneg") + "(button b (a 2))")

    @pytest.mark.parametrize("body", ["(animation a", "(func[movement] a"])
    def test_a_target_that_reads_a_parameter_is_checked_for_each_shape_of_its_type(self, body):
        src = f"{body} ((circle w)) (move w.r (to 3) (duration 1))) (button b (a e))"
        compile_error(BODY_SCENE + src)
        accepted(BODY_SCENE.replace("(+ k 1)", "2") + src)

    def test_two_parameters_that_may_name_one_shape(self):
        src = (
            "(animation a ((circle p) (circle q)) (at-once (move p.r (to 3) (duration 1))"
            " (move q.r (to 2) (duration 1)))) (button b (a c e))"
        )
        compile_error(BODY_SCENE.replace("(+ k 1)", "2") + src)
