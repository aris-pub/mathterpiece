"""Conformance tests of the rule ends-read-at-start (docs/spec/time.md).

When the runtime reads each end is checked with the runtime. The compiler writes the to of each
movement as an expression that the runtime reads when the movement starts, and never as the
value of that expression when the page opens."""

from .. import support
from ._shared import button, effect, moves, mtpc, rule


def reads(d: dict, step: dict) -> list:
    return [d["objects"][i]["name"] for i, _ in support.reads(step["to"])]


@rule("ends-read-at-start")
class TestEndsReadAtStart:
    def test_two_movements_that_swap_two_values(self):
        d = mtpc(button("(at-once (defaults (duration 1)) (move k (to j)) (move j (to k)))"))
        first, second = moves(effect(d))
        assert reads(d, first) == ["j"]
        assert reads(d, second) == ["k"]

    def test_a_movement_that_reads_what_the_movement_before_it_wrote(self):
        d = mtpc(button("(in-order (defaults (duration 0)) (move k (to 5)) (move j (to k)))"))
        _, second = moves(effect(d))
        assert reads(d, second) == ["k"]
