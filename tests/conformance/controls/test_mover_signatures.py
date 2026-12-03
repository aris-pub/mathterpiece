"""Conformance tests of the rule mover-signatures (docs/spec/controls.md)."""

from ._shared import accepted, pytest, refused, rule

K = "(real k 0) (animation go () (move k (to 1))) (movement m k (to 1)) "
MOVERS = ["button", "play", "stepper"]


@rule("mover-signatures")
class TestTheEffectIsRequired:
    @pytest.mark.parametrize("kind", MOVERS)
    @pytest.mark.parametrize(
        "effect", ["(move k (to 1))", "(jump k 1)", "(go)", "m", "(in-order (go) (wait 1))"]
    )
    def test_an_effect(self, kind, effect):
        accepted(f"{K}({kind} s {effect} (label 'a'))")

    @pytest.mark.parametrize("kind", MOVERS)
    @pytest.mark.parametrize("args", ["", "(label 'a')", "(active false)", "doc@'a'", "(<= k 1)"])
    def test_no_effect(self, kind, args):
        refused(f"{K}({kind} s {args})", "mover-signatures")

    def test_the_labels_of_a_play_may_be_left_out(self):
        accepted(f"{K}(play s (go))")
        accepted(f"{K}(play s (go) (labels 'a'))")

    @pytest.mark.parametrize("kind", MOVERS)
    @pytest.mark.parametrize("value", ["none", "k", "c", "3", "'x'", "[0 0]", "{}", "{(go)}", "v"])
    def test_the_effect_is_a_movement(self, kind, value):
        src = "(scene s (circle c (r 1))) (canvas v s) "
        refused(f"{K}{src}({kind} b {value})", "mover-signatures")
