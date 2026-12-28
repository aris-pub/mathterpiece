"""Conformance tests of the rule mover-signatures (docs/spec/controls.md)."""

from ._shared import accepted, compile_error, mtpc, pytest, refused, rule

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

    @pytest.mark.parametrize("kind", MOVERS)
    @pytest.mark.parametrize(
        "effect, plain",
        [
            ("(let ((q (go))) q)", "(go)"),
            ("(let ((q m)) q)", "m"),
            ("(let ((q c)) (grow q))", "(grow c)"),
            ("(let ((a 1) (b (* 2 a))) (move k (to b)))", "(move k (to (* 2 1)))"),
        ],
    )
    def test_a_let_that_is_the_effect(self, kind, effect, plain):
        src = K + "(scene s (circle c (r 1))) (animation grow ((circle p)) (move p.r (to 2))) "

        def steps(effect: str):
            d = mtpc(f"{src}({kind} b {effect})")
            return [o.get("steps") for o in d["objects"] if o["kind"] == "animation"]

        assert steps(effect) == steps(plain) != [None]

    @pytest.mark.parametrize("kind", MOVERS)
    def test_the_name_of_an_animation_whose_parameter_has_no_default(self, kind):
        src = "(scene s (circle c (r 1))) (animation grow ((circle p)) (move p.r (to 2))) "
        accepted(f"{src}({kind} b (grow c))")
        compile_error(f"{src}({kind} b grow)")

    @pytest.mark.parametrize("kind", MOVERS)
    def test_a_let_that_is_the_effect_and_holds_no_movement(self, kind):
        refused(f"{K}({kind} b (let ((q 3)) q))", "mover-signatures")

    def test_the_labels_of_a_play_may_be_left_out(self):
        accepted(f"{K}(play s (go))")
        accepted(f"{K}(play s (go) (labels 'a'))")

    @pytest.mark.parametrize("kind", MOVERS)
    @pytest.mark.parametrize("value", ["none", "k", "c", "3", "'x'", "[0 0]", "{}", "{(go)}", "v"])
    def test_the_effect_is_a_movement(self, kind, value):
        src = "(scene s (circle c (r 1))) (canvas v s) "
        refused(f"{K}{src}({kind} b {value})", "mover-signatures")


@rule("mover-signatures")
class TestButtonsKnownWhenCompiling:
    def test_buttons_known_when_compiling(self):
        accepted("(real k 0) (play p (move k (to 1) (duration 1)) (buttons true))")

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.137: the compiler accepts it")
    def test_buttons_known_only_while_drawing(self):
        compile_error(
            "(real k 0) (bool b false) (toggle t b)"
            " (play p (move k (to 1) (duration 1)) (buttons b))"
        )

