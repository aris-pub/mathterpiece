"""Conformance tests of the rule collection-signatures (docs/spec/scene.md)."""

from ._shared import (
    FRAME,
    FRAMES,
    GROUP_ATTRIBUTES,
    POINTER_EVENTS,
    accepted,
    compile_error,
    mtpc,
    obj,
    pytest,
    rule,
    same_meaning,
    scene,
    value,
)

READS = [
    "(group g (clip (rect w)) (circle c)) ## (real|none v g.clip.width)",
    "(group g (fixed-size true) (circle c)) ## (bool v g.fixed-size)",
    "(group g (doc 'a group') (circle c)) ## (string v g.doc)",
    "(row g (gap 2) (circle c)) ## (real v g.gap)",
    "(column g (align 'left') (circle c)) ## (string v g.align)",
]


@rule("collection-signatures")
class TestCollectionSignatures:
    @pytest.mark.parametrize("head", ["group", "row", "column"])
    def test_each_head_declares_a_group(self, head):
        assert obj(mtpc(scene(f"({head} g (circle c))")), "g")["kind"] == "group"

    def test_the_defaults_of_a_row_and_a_column(self):
        same_meaning(
            scene("(row g (circle c))"), scene("(row g (gap 0) (align 'middle') (circle c))")
        )
        same_meaning(
            scene("(column g (circle c))"), scene("(column g (gap 0) (align 'middle') (circle c))")
        )

    def test_the_default_of_fixed_size(self):
        same_meaning(
            scene("(group g (circle c))"), scene("(group g (fixed-size false) (circle c))")
        )

    @GROUP_ATTRIBUTES
    def test_the_default_of_clip(self):
        same_meaning(scene("(group g (circle c))"), scene("(group g (clip none) (circle c))"))

    @FRAMES
    @pytest.mark.parametrize("head", ["group", "row", "column"])
    def test_the_frame_of_a_group(self, head):
        accepted(scene(f"({head} g {FRAME} (circle c))"))

    def test_the_choices_of_align(self):
        for align in ("top", "middle", "bottom"):
            accepted(scene(f"(row g (align '{align}') (circle c))"))
        for align in ("left", "middle", "right"):
            accepted(scene(f"(column g (align '{align}') (circle c))"))
        compile_error(scene("(row g (align 'left') (circle c))"))
        compile_error(scene("(column g (align 'top') (circle c))"))

    def test_a_group_takes_no_gap_and_no_align(self):
        compile_error(scene("(group g (gap 1) (circle c))"))
        compile_error(scene("(group g (align 'top') (circle c))"))

    def test_the_named_arguments_of_a_group_are_only_those_of_its_signature(self):
        compile_error(scene("(group g (fill #'ff0000') (circle c))"))
        compile_error(scene("(group g (x 1) (circle c))"))

    @POINTER_EVENTS
    def test_a_group_takes_no_pointer_events(self):
        compile_error(scene("(group g (pointer-events false) (circle c))"))

    @GROUP_ATTRIBUTES
    @pytest.mark.parametrize("group, read", [r.split(" ## ") for r in READS])
    def test_each_named_argument_is_an_attribute(self, group, read):
        accepted(scene(group) + " " + read)

    def test_a_group_has_its_name_and_its_members(self):
        src = scene("(group g (circle c))")
        assert value(src + " (string v g.name)", "v") == "g"
        assert value(src + " (int v g.members.length)", "v") == 1

    def test_the_members_of_a_group(self):
        accepted(
            scene(
                "(bool on true) (group g (circle c) (circle|none d) (exists-when d on)"
                " (let ((a 2)) (circle e (r a))) (foreach i 2 (circle @'f-{i}')))"
            )
        )

    def test_a_variable_is_not_a_member_of_a_group(self):
        compile_error(scene("(group g (real k 1) (circle c))"))
