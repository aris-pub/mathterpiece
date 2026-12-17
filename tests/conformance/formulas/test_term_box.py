"""Conformance tests of the rule term-box (docs/spec/formulas.md)."""

from ._shared import accepted, rule


@rule("term-box")
class TestTermBox:
    def test_a_box_behind_a_term(self):
        accepted(
            "(formula f $'\\term{v}{x}' (term v (padding 2) (rounding 1) (outline #'blue')))"
            " (button b (move f.v.background (from #'transparent') (to #'yellow') (duration 0.2)))"
        )
