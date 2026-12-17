"""Conformance tests of the rule play-labels (docs/spec/time.md).

What a play shows is checked with the runtime. The compiler writes the strings of (labels …) into
the .mtpc, in order."""

from ._shared import K, compile_error, mtpc, obj, pytest, rejected, rule

STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"


@rule("play-labels")
class TestPlayLabels:
    def test_the_labels_are_written_in_order(self):
        d = mtpc(K + f"(play p {STEPS} (buttons true) (labels 'Grow' 'Shrink'))")
        assert obj(d, "p")["labels"] == ["Grow", "Shrink"]

    def test_fewer_labels_than_steps(self):
        d = mtpc(K + f"(play p {STEPS} (buttons true) (labels 'Grow'))")
        assert obj(d, "p")["labels"] == ["Grow"]

    def test_a_play_with_no_labels(self):
        assert not obj(mtpc(K + f"(play p {STEPS})"), "p").get("labels")

    def test_a_label_is_a_string(self):
        compile_error(K + f"(play p {STEPS} (labels 1 2))")

    def test_a_stepper_takes_no_labels(self):
        rejected(K + f"(stepper p {STEPS} (labels 'a' 'b'))")

    @pytest.mark.xfail(
        strict=True,
        reason="mtp-ydd4.7.127: a label that is not known when compiling stops the compiler",
    )
    def test_a_label_that_is_not_known_when_compiling(self):
        compile_error(K + f"(string s 'a') (play p {STEPS} (labels s 'b'))")
