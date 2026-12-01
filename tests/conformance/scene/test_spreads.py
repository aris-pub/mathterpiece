"""Conformance tests of the rule spreads (docs/spec/scene.md)."""

from ._shared import SPREAD_NONE, accepted, compile_error, rule, scene, value, writes

TWO = scene("(group g (circle a (r 1)) (circle b (r 2)))")

NESTED = scene("(group h (circle a (r 1)) (group k (circle b (r 2))))")

MIXED = scene("(group g (circle a (r 1)) (rect b))")


@rule("spreads")
class TestSpreads:
    def test_a_read_is_the_list_of_the_attribute_of_each_member(self):
        accepted(TWO + " (list[real] v g.r)")
        assert value(TWO + " (int v g.r.length)", "v") == 2

    @SPREAD_NONE
    def test_a_member_with_no_such_attribute_gives_none(self):
        accepted(MIXED + " (list[real|none] v g.r)")
        assert value(MIXED + " (int v g.r.length)", "v") == 2

    def test_a_member_with_no_such_attribute_makes_the_type_include_none(self):
        compile_error(MIXED + " (list[real] v g.r)")

    @SPREAD_NONE
    def test_a_member_that_is_a_group_gives_its_own_spread(self):
        assert value(NESTED + " (int v h.r.length)", "v") == 2

    def test_a_write_to_each_shape_in_the_group(self):
        accepted(TWO + writes("g.r", "3", "g"))
        accepted(TWO + writes("g.fill", "#'ff0000'", "g"))

    def test_a_write_to_the_shapes_in_a_group_in_the_group(self):
        accepted(NESTED + writes("h.r", "3", "h"))

    def test_an_attribute_that_the_group_has_is_not_a_spread(self):
        accepted(TWO + " (string v g.name)")
