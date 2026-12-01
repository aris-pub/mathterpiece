"""Conformance tests of the rule group-target-start (docs/spec/time.md).

Which value the runtime reads as X0 is checked with the runtime. The compiler accepts a movement
whose target stands for an attribute of several members, writes the group as its target, and
writes the members in the order in which the runtime draws them."""

from ._shared import SCENE, button, effect, ends, moves, mtpc, obj, rule, target


@rule("group-target-start")
class TestGroupTargetStart:
    def test_a_movement_of_an_attribute_of_the_members_of_a_group(self):
        d = mtpc(button("(move g.r (to 3) (duration 1))", SCENE))
        (step,) = moves(effect(d))
        assert target(d, step) == ("g", "r")
        assert ends(d, step)["from"] is None
        assert obj(d, "g")["members"] == [d["names"]["a"], d["names"]["e"]]
