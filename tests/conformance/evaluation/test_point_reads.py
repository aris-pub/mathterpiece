"""Conformance tests of the rule point-reads (docs/spec/evaluation.md)."""

from ._shared import mtpc, obj, pytest, rule

SCENE = "(scene s (circle o (x 1)) (group g (shift-x 5) (circle p (x 1)) (circle q (pos o.pos))))"


def deps(src: str, name: str, attr: str | None = None) -> list:
    o = obj(mtpc(src), name)
    slot = o["attrs"][attr] if attr else o["value"]
    return [tuple(d) for d in slot["deps"]]


@rule("point-reads")
class TestPointReads:
    def test_a_read_from_outside_a_group_applies_its_frames(self):
        got = deps(SCENE + " (real k p.x)", "k")
        assert sum(1 for x in got if x[1] == "translate") >= 2

    @pytest.mark.xfail(
        strict=True, reason="mtp-ydd4.7.130: the frames of the reader are not undone"
    )
    def test_a_read_from_inside_a_group_undoes_its_frames(self):
        got = deps(SCENE, "g.q", "x")
        assert sum(1 for x in got if x[1] == "translate") >= 2
