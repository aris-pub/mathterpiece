"""Conformance tests of the rule seed-parameters (docs/spec/time.md)."""

from ._shared import (
    accepted,
    compile_error,
    effect,
    moves,
    mtpc,
    pytest,
    rule,
    target,
)

RAND = "(import rand dice-roll next-seed) (rand-seed s 1) (rand-seed t 2) (real k 0) "
REROLL = "(animation reroll ((rand-seed r)) (jump r (next-seed r))) "


@rule("seed-parameters")
class TestSeedParameters:
    def test_dice_roll_writes_to_the_seed_that_is_its_argument(self):
        d = mtpc(RAND + "(button b (dice-roll s))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("s", None)

    def test_a_declared_animation_writes_to_the_seed_that_is_its_argument(self):
        d = mtpc(RAND + REROLL + "(button b (reroll t))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("t", None)

    def test_a_parameter_of_a_type_declared_as_rand_seed(self):
        roll = "(type roll rand-seed) (animation reroll ((roll r)) (jump r (next-seed r))) "
        d = mtpc(RAND + roll + "(button b (reroll t))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("t", None)

    @pytest.mark.parametrize("argument", ["k", "(next-seed s)", "1"])
    def test_an_argument_that_is_not_the_name_of_a_seed(self, argument):
        accepted(RAND + "(button b (dice-roll s))")
        compile_error(RAND + f"(button b (dice-roll {argument}))")

    @pytest.mark.parametrize("argument", ["k", "(next-seed s)", "1"])
    def test_an_argument_of_a_declared_animation_that_is_not_the_name_of_a_seed(self, argument):
        accepted(RAND + REROLL + "(button b (reroll t))")
        compile_error(RAND + REROLL + f"(button b (reroll {argument}))")

    def test_an_argument_of_a_parameter_of_a_type_declared_as_rand_seed(self):
        roll = "(type roll rand-seed) (animation reroll ((roll r)) (jump r (next-seed r))) "
        compile_error(RAND + roll + "(button b (reroll k))")

    def test_a_seed_parameter_passed_on_to_another_animation(self):
        twice = "(animation twice ((rand-seed q)) (in-order (reroll q) (reroll q))) "
        accepted(RAND + REROLL + twice + "(button b (twice t))")
