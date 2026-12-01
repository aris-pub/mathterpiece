"""Conformance tests of the rule seed-parameters (docs/spec/time.md)."""

from ._shared import (
    DICE_ROLL,
    TEMPLATE,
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
    @DICE_ROLL
    def test_dice_roll_writes_to_the_seed_that_is_its_argument(self):
        d = mtpc(RAND + "(button b (dice-roll s))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("s", None)

    @TEMPLATE
    def test_a_declared_animation_writes_to_the_seed_that_is_its_argument(self):
        d = mtpc(RAND + REROLL + "(button b (reroll t))")
        (step,) = moves(effect(d))
        assert target(d, step) == ("t", None)

    @DICE_ROLL
    @pytest.mark.parametrize("argument", ["k", "(next-seed s)", "1"])
    def test_an_argument_that_is_not_the_name_of_a_seed(self, argument):
        accepted(RAND + "(button b (dice-roll s))")
        compile_error(RAND + f"(button b (dice-roll {argument}))")
