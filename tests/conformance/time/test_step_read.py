"""Conformance tests of the rules step-read and explore-mode (docs/spec/time.md).

How the runtime reads the step from the containers, and what a play and a stepper show at step 0,
are checked with the runtime. The compiler gives a play and a stepper the attributes step and
playing, which start at 0 and false, so each is in explore mode until the runtime reads its
step."""

from ._shared import K, mtpc, obj, pytest, rule

STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"


@rule("step-read")
class TestStepRead:
    @pytest.mark.parametrize("head", ["play", "stepper"])
    def test_the_attributes_step_and_playing(self, head):
        attrs = obj(mtpc(K + f"({head} p {STEPS})"), "p")["attrs"]
        assert attrs["step"] == {"free": 0, "type": "int"}
        assert attrs["playing"] == {"free": False, "type": "bool"}

    def test_a_button_has_no_step(self):
        attrs = obj(mtpc(K + f"(button p {STEPS})"), "p")["attrs"]
        assert "step" not in attrs
        assert "playing" not in attrs


@rule("explore-mode")
class TestExploreMode:
    @pytest.mark.parametrize("head", ["play", "stepper"])
    def test_the_step_is_0_in_the_mtpc(self, head):
        assert obj(mtpc(K + f"({head} p {STEPS})"), "p")["attrs"]["step"]["free"] == 0
