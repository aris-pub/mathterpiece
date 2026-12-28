"""Conformance tests of the rules play-pause, play-button, play-bars, play-scrub and stepper-inputs
(docs/spec/time.md).

What each input of a play and of a stepper does is checked with the runtime. The compiler writes
into the .mtpc what the runtime needs for them: the effect once, with its steps in order, each
container to which a movement of the effect writes, the buttons of a play, and its priority when
it has one."""

from ._shared import K, compile_error, effect, moves, mtpc, obj, pytest, rejected, rule, target

STEPS = "(in-order (move k (to 1) (duration 1)) (move k (to 2) (duration 1)))"


@rule("play-pause")
class TestPlayPause:
    def test_the_containers_to_which_a_play_writes(self):
        d = mtpc(
            K + "(scene s (circle c (r 1)))\n"
            "(play p (in-order (move k (to 1) (duration 1))"
            " (at-once (move j (to 1) (duration 1)) (move c.r (to 2) (duration 1)))))"
        )
        found = {target(d, step) for step in moves(effect(d, "p"))}
        assert found == {("k", None), ("j", None), ("c", "r")}


@rule("play-button")
class TestPlayButton:
    def test_the_effect_of_a_play_is_written_with_its_steps_in_order(self):
        d = mtpc(
            K + "(play p (in-order (move k (to 1) (duration 1)) (move j (to 1) (duration 2))"
            " (move k (to 0) (duration 3))))"
        )
        assert obj(d, "p")["kind"] == "play"
        assert [step["duration"] for step in moves(effect(d, "p"))] == [1, 2, 3]

    def test_a_play_takes_an_effect(self):
        compile_error(K + "(play p)")


@rule("play-bars")
class TestPlayBars:
    def test_buttons_true(self):
        d = mtpc(K + f"(play p {STEPS} (buttons true))")
        assert obj(d, "p")["attrs"]["buttons"]["free"] is True

    def test_no_buttons(self):
        assert obj(mtpc(K + f"(play p {STEPS})"), "p")["attrs"]["buttons"]["free"] is False

    def test_buttons_is_a_bool(self):
        compile_error(K + f"(play p {STEPS} (buttons 2))")

    def test_a_stepper_takes_no_buttons(self):
        rejected(K + f"(stepper p {STEPS} (buttons true))")


@rule("play-scrub")
class TestPlayScrub:
    def test_a_play_with_no_priority(self):
        assert obj(mtpc(K + f"(play p {STEPS})"), "p").get("priority") is None

    def test_a_play_with_a_priority(self):
        assert obj(mtpc(K + f"(play p {STEPS} (priority 800))"), "p")["priority"] == 800


@rule("stepper-inputs")
class TestStepperInputs:
    def test_the_effect_of_a_stepper_is_written_with_its_steps_in_order(self):
        d = mtpc(
            K + "(stepper p (in-order (move k (to 1) (duration 1)) (jump j 1)"
            " (move k (to 0) (duration 3))))"
        )
        assert obj(d, "p")["kind"] == "stepper"
        assert [step["duration"] for step in moves(effect(d, "p"))] == [1, 0, 3]

    @pytest.mark.parametrize("head", ["stepper"])
    def test_a_stepper_takes_an_effect(self, head):
        compile_error(K + f"({head} p)")
