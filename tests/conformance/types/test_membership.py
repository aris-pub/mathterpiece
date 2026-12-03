"""Conformance tests of the rule membership (docs/spec/types.md)."""

from ._shared import accepted, rule


@rule("membership")
class TestMembership:
    def test_is_narrows_a_union(self):
        accepted("(func size ((point|circle p)) (if (is p circle) p.r 0))")
