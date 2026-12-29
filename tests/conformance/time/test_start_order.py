"""Conformance tests of the rule start-order (docs/spec/time.md).

The order in which the runtime starts the movements is checked with the runtime. The compiler
keeps the members of each group in the order written."""

from ._shared import button, effect, group, moves, mtpc, rule, target


@rule("start-order")
class TestStartOrder:
    def test_the_members_keep_the_order_written(self):
        d = mtpc(button("(in-order (defaults (duration 0)) (move k (to 5)) (move j (to k)))"))
        steps = effect(d)
        assert group(steps)["defaults"]["lag"] == 1
        assert [target(d, step) for step in moves(steps)] == [("k", None), ("j", None)]

    def test_the_movements_inside_a_member_keep_their_place(self):
        d = mtpc(
            button(
                "(in-order (defaults (duration 0)) (move k (to 5))"
                " (at-once (move j (to k)) (move none (duration 1))))"
            )
        )
        steps = effect(d)
        assert group(steps)["defaults"]["lag"] == 1
        assert group(group(steps)["members"][1])["defaults"]["lag"] == 0
        assert [target(d, step) for step in moves(steps)] == [("k", None), ("j", None)]
