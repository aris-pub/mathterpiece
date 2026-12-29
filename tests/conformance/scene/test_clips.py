"""Conformance tests of the rule clips (docs/spec/scene.md)."""

from ..support import format_errors, raw_mtpc
from ._shared import (
    CLIP_SHAPES,
    NOT_CLIP_SHAPES,
    accepted,
    compile_error,
    mtpc,
    obj,
    pytest,
    rule,
    scene,
    value,
    writes,
)

MOTIF = "(motif m () (circle c (r 2)) (rect d)) "


@rule("clips")
class TestClips:
    @pytest.mark.parametrize("kind", CLIP_SHAPES)
    def test_the_kinds_of_shape_of_a_clip(self, kind):
        accepted(scene(f"(group g (clip {CLIP_SHAPES[kind]}) (circle a))"))

    @pytest.mark.parametrize("kind", NOT_CLIP_SHAPES)
    def test_the_other_kinds_of_shape(self, kind):
        compile_error(scene(f"(group g (clip {NOT_CLIP_SHAPES[kind]}) (circle a))"))

    def test_a_bezier(self):
        accepted(scene("(group g (bezier w) (circle a))"))
        compile_error(scene("(group g (clip (bezier w)) (circle a))"))

    @pytest.mark.parametrize("head", ["row", "column"])
    def test_a_clip_on_a_row_or_a_column(self, head):
        accepted(scene(f"({head} g (clip (rect w (width 4))) (circle a))"))

    def test_a_clip_on_a_shape_declared_with_a_motif(self):
        d = mtpc(MOTIF + scene("(m mm (clip (circle w (r 1))))"))
        assert obj(d, "mm")["clip"] == d["names"]["w"]
        assert d["names"]["w"] not in obj(d, "mm")["members"]
        assert obj(d, "w")["kind"] == "circle"

    def test_the_clip_of_a_shape_declared_with_a_motif_fits_the_schema(self):
        assert format_errors(raw_mtpc(MOTIF + scene("(m mm (clip (circle w (r 1))))"))) == []

    def test_the_clip_of_a_shape_declared_with_a_motif_is_read(self):
        m = accepted(MOTIF + scene("(m mm (clip (rect w (width 4))))") + " (real v w.width)")
        assert m.get("v").value.expr.args[:2] == (m.id("w"), "width")

    def test_a_free_attribute_of_the_clip_of_a_shape_declared_with_a_motif_is_written_to(self):
        src = MOTIF + scene("(m mm (clip (rect w (width 4))))")
        accepted(src + writes("w.width", "0", "mm"))

    def test_a_clip_on_a_shape_that_is_not_a_collection(self):
        compile_error(scene("(circle c (clip (rect w)))"))

    def test_a_clip_declared_with_none(self):
        compile_error(scene("(group g (clip (rect|none w (width 2))) (circle a))"))

    def test_a_clip_always_exists(self):
        compile_error(
            scene("(bool on true) (group g (clip (rect w)) (circle a)) (exists-when w on)")
        )

    def test_the_clip_is_not_a_member(self):
        src = scene("(group g (clip (rect w)) (circle a))")
        d = mtpc(src)
        assert obj(d, "g")["clip"] == d["names"]["w"]
        assert d["names"]["w"] not in obj(d, "g")["members"]
        assert value(src + " (int v g.members.length)", "v") == 1

    def test_the_clip_is_read(self):
        accepted(scene("(group g (clip (rect w (width 4))) (circle a))") + " (real v w.width)")

    def test_a_free_attribute_of_the_clip_is_written_to(self):
        src = scene("(group g (clip (rect w (width 4))) (circle a))")
        accepted(src + writes("w.width", "0", "a"))

    def test_a_bound_attribute_of_the_clip_is_not_written_to(self):
        src = "(real k 4 (>= 0)) " + scene("(group g (clip (rect w (width k))) (circle a))")
        compile_error(src + writes("w.width", "0", "a"))
