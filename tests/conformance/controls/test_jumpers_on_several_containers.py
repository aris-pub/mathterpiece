"""Conformance tests of the rules jumpers-on-several-containers and select-choice
(docs/spec/controls.md): the compiler accepts a jumper whose target stands for several containers,
and writes the containers that it writes to. What each jumper shows is a matter of the runtime."""

from ._shared import control, pytest, rule

GROUP = (
    "(scene s (group g (circle a (r 1)) (circle b (r 2)))"
    " (group p (polyline q (points {[0 0] [1 1]})) (polyline z (points {[0 0]})))) "
)


@rule("jumpers-on-several-containers")
class TestJumpersOnSeveralContainers:
    @pytest.mark.parametrize(
        "jumper",
        [
            "(slider f g.r (from 0) (to 3))",
            "(range-slider f g.r b.r (from 0) (to 3))",
            "(number-field f g.r)",
            "(toggle f g.pointer-events)",
            "(select f g.r (opt 1) (opt 2.5))",
            "(multi-select f p.points (opt [0 0]) (opt [1 1]))",
        ],
    )
    def test_the_target_is_the_attribute_of_each_member(self, jumper):
        o = control(GROUP + jumper)
        one, other = o["low"] if "low" in o else o["target"]
        assert one[0] != other[0]
        assert one[1] == other[1] and one[1] in ("r", "pointer-events", "points")


@rule("select-choice")
class TestSelectChoice:
    def test_a_select_writes_to_its_target(self):
        o = control("(string m 'x') (select f m (opt 'x') (opt 'y'))")
        assert o["target"] == [[0, None]]
