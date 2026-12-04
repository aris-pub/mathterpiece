"""Conformance tests of the rule show-and-hide-movements (docs/spec/lifecycle.md)."""

from ._shared import accepted, appear, compile_error, pytest, rule, shown

KINDS = pytest.mark.parametrize("kind", ["on-show", "on-hide"])


@rule("show-and-hide-movements")
class TestShowAndHideMovements:
    @KINDS
    def test_a_movement_that_writes_to_the_drawn_and_the_opacity_of_its_source(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))

    @KINDS
    def test_a_movement_that_leaves_out_the_drawn(self, kind):
        compile_error(shown(f"({kind} c (move c.opacity (to 1) (duration 1)))"))

    @KINDS
    def test_a_movement_that_leaves_out_the_opacity(self, kind):
        compile_error(shown(f"({kind} c (move c.drawn (to 1) (duration 1)))"))

    @KINDS
    def test_a_group_whose_movement_writes_through_the_group(self, kind):
        accepted(shown(f"({kind} g {appear('g')})"))

    @KINDS
    def test_a_group_whose_movement_writes_to_each_member(self, kind):
        accepted(shown(f"({kind} g {appear('a', 'e')})"))

    @KINDS
    def test_a_group_whose_movement_leaves_out_a_member(self, kind):
        accepted(shown(f"({kind} g {appear('a', 'e')})"))
        compile_error(shown(f"({kind} g {appear('a')})"))
        compile_error(
            shown(
                f"({kind} g (at-once (move g.drawn (to 1) (duration 0))"
                " (move a.opacity (to 1) (duration 1))))"
            )
        )

    @KINDS
    def test_a_member_named_through_its_group(self, kind):
        accepted(shown(f"({kind} g.a {appear('g.a')})"))
        compile_error(shown(f"({kind} g.a (move g.a.r (to 1) (duration 1)))"))
        compile_error(shown(f"({kind} g.a (move g.a.drawn (to 1) (duration 1)))"))
