"""Conformance tests of the rule ends-read-at-start (docs/spec/time.md).

When the runtime reads each end is checked with the runtime. The compiler writes the to of each
movement as an expression that the runtime reads when the movement starts, and never as the
value of that expression when the page opens."""

from ._shared import GROUPS, button, effect, ends, moves, mtpc, rule


def reads(d: dict, step: list) -> list:
    to = ends(d, step)["to"]
    assert "bound" in to
    return [d["objects"][i]["name"] for i, _ in to["deps"]]


@rule("ends-read-at-start")
class TestEndsReadAtStart:
    @GROUPS
    def test_two_movements_that_swap_two_values(self):
        d = mtpc(button("(at-once (defaults (duration 1)) (move k (to j)) (move j (to k)))"))
        first, second = moves(effect(d))
        assert reads(d, first) == ["j"]
        assert reads(d, second) == ["k"]

    @GROUPS
    def test_a_movement_that_reads_what_the_movement_before_it_wrote(self):
        d = mtpc(button("(in-order (defaults (duration 0)) (move k (to 5)) (move j (to k)))"))
        _, second = moves(effect(d))
        assert reads(d, second) == ["k"]
