"""Conformance tests of the rule dot-name-part (docs/spec/core.md)."""

from ._shared import SCENE, accepted, compile_error, rule, value


@rule("dot-name-part")
class TestDotPart:
    def test_an_attribute(self):
        m = accepted(SCENE + "(real v (. q 'r'))")
        assert m.get("v").value.expr.args[:2] == (m.id("q"), "r")

    def test_a_position(self):
        assert value("(list[real] xs {3 4} (const)) (real v (. xs 1))", "v") == 4

    def test_a_member_of_a_group_by_its_position(self):
        m = accepted(SCENE + "(real v (. (. g 0) 'r'))")
        assert m.get("v").value.expr.args[:2] == (m.id("q"), "r")

    def test_k_is_any_expression(self):
        # N.A is (. N 'A') whatever names are in scope (Rule sugar-rewrites), so an index held
        # by a name is written (. N K).
        assert value("(list[real] xs {3 4} (const)) (real v (let ((r 1)) (. xs r)))", "v") == 4
        compile_error("(list[real] xs {3 4} (const)) (real v (let ((r 1)) xs.r))")

    def test_a_member_is_read_by_its_name(self):
        assert (
            value(
                "(color yellow #'red') (record n (color yellow #'gold' (const)))"
                " (color v (. n 'yellow'))",
                "v",
            )
            == "#ffd700ff"
        )
