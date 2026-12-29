"""Conformance tests of the rule step-states (docs/spec/time.md).

The values that the runtime writes when it sets a state are checked with the runtime. The compiler
writes into the .mtpc what the runtime works each state out from: the steps of the effect in
order, the to of each movement, and the jump that a from is."""

from ._shared import K, effect, group, moves, mtpc, obj, rule, target

FROM = "(play p (in-order (move k (from 0) (to 1) (duration 1)) (move j (to 5) (duration 1))))"


@rule("step-states")
class TestStepStates:
    def test_each_step_is_an_item_of_the_effect(self):
        assert len(group(effect(mtpc(K + FROM), "p"))["members"]) == 2

    def test_a_from_in_step_1_is_a_movement_of_duration_0_before_the_movement(self):
        d = mtpc(K + FROM)
        jump, move = moves(group(effect(d, "p"))["members"][0])
        assert target(d, jump) == target(d, move) == ("k", None)
        assert (jump["duration"], move["duration"]) == (0, 1)
        assert jump["to"][2] == 0
        assert move["to"][2] == 1

    def test_the_to_of_a_later_step(self):
        d = mtpc(K + FROM)
        (move,) = moves(group(effect(d, "p"))["members"][1])
        assert target(d, move) == ("j", None)
        assert move["to"][2] == 5

    def test_a_to_that_reads_a_container_is_evaluated_by_the_runtime(self):
        d = mtpc(K + "(real a 2) (play p (in-order (move k (to a) (duration 1)) (wait 1)))")
        (move,) = moves(effect(d, "p"))
        assert move["to"] == ["read", "real", d["names"]["a"], None]

    def test_the_guards_of_a_play_are_written(self):
        d = mtpc(K + "(play p (in-order (move k (to 5) (duration 1)) (wait 1)) (<= k 3))")
        (guard,) = obj(d, "p")["guards"]
        assert guard["op"] == "<="
        assert guard["limit"][2] == 3
