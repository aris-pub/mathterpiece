"""Conformance tests of the rule play-rest (docs/spec/time.md).

When each step starts is checked with the runtime. The compiler writes the rest of a play into the
.mtpc as a number of seconds."""

from ._shared import K, accepted, compile_error, mtpc, obj, pytest, rejected, rule

STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"


@rule("play-rest")
class TestPlayRest:
    def test_the_rest_is_written_in_seconds(self):
        assert obj(mtpc(K + f"(play p {STEPS} (rest 0.5))"), "p")["attrs"]["rest"]["const"] == 0.5

    def test_a_rest_that_is_a_const(self):
        assert (
            obj(mtpc(K + f"(real a const@0.5) (play p {STEPS} (rest a))"), "p")["attrs"]["rest"][
                "const"
            ]
            == 0.5
        )

    def test_a_play_with_no_rest(self):
        assert not obj(mtpc(K + f"(play p {STEPS})"), "p").get("rest")

    def test_a_rest_below_0(self):
        compile_error(K + f"(play p {STEPS} (rest -1))")

    def test_a_stepper_and_a_button_take_no_rest(self):
        rejected(K + f"(stepper p {STEPS} (rest 1))")
        rejected(K + f"(button p {STEPS} (rest 1))")
        accepted(K + f"(stepper p {STEPS})")

    @pytest.mark.xfail(
        strict=True,
        reason="mtp-ydd4.7.127: a rest that is not known when compiling stops the compiler",
    )
    def test_a_rest_that_is_not_known_when_compiling(self):
        compile_error(K + f"(real a 1 (>= 0)) (play p {STEPS} (rest a))")
