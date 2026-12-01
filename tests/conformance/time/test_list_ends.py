"""Conformance tests of the rule list-ends (docs/spec/time.md).

That such a movement writes X1 from its start is checked with the runtime."""

from ._shared import accepted, rule


@rule("list-ends")
class TestListEnds:
    def test_a_movement_between_lists_of_different_lengths(self):
        accepted("(list[real] xs {0 1}) (button b (move xs (to {1 2 3}) (duration 1)))")
