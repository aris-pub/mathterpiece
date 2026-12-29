"""Conformance tests of the rule group-target-start (docs/spec/time.md).

Which value the runtime reads as X0 is checked with the runtime. The compiler accepts a movement
whose target stands for an attribute of several members, writes the group as its target, and
writes the members in the order in which the runtime draws them."""

from ._shared import SCENE, button, effect, moves, mtpc, rule


@rule("group-target-start")
class TestGroupTargetStart:
    def test_a_movement_of_an_attribute_of_the_members_of_a_group(self):
        d = mtpc(button("(move g.r (to 3) (duration 1))", SCENE))
        (move,) = moves(effect(d))
        assert move["target"] == [[d["names"]["a"], "r"], [d["names"]["e"], "r"]]
