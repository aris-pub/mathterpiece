"""Conformance tests of the rule jumper-signatures (docs/spec/controls.md)."""

from ._shared import accepted, pytest, refused, rule

SCENE = "(scene s (circle c (r 1)) (arc a (r 1)) (group g (circle d (r 1)))) "


@rule("jumper-signatures")
class TestTheTargetOfADial:
    @pytest.mark.parametrize(
        "declared",
        [
            "(angle k 0)",
            "((modular real 0 1) k 0)",
            "((modular int 0 12) k 0)",
            "(type hour (modular int 0 12)) (hour k 0)",
        ],
    )
    def test_a_modular_type(self, declared):
        accepted(f"{declared} (dial s k)")

    @pytest.mark.parametrize(
        "declared",
        [
            "(real k 0)",
            "(int k 0)",
            "(ratio k 1/2)",
            "(real k 0 (>= 0) (<= 360))",
            "(string k 'a')",
            "(bool k true)",
            "(point k [0 0])",
            "(list[real] k {0 1})",
            "(angle|none k none)",
        ],
    )
    def test_any_other_type(self, declared):
        refused(f"{declared} (dial s k)", "jumper-signatures")

    @pytest.mark.parametrize("target", ["c.rotate", "a.from", "g.rotate", "c.r"])
    def test_an_attribute_of_a_shape_that_is_a_real(self, target):
        refused(f"{SCENE}(dial t {target})", "jumper-signatures")

    def test_a_target_in_a_foreach(self):
        src = "(foreach i 2 ({} (name f'k{{i}}') 0) (dial (name f'd{{i}}') (name f'k{{i}}')))"
        accepted(src.format("angle"))
        refused(src.format("real"), "jumper-signatures")
