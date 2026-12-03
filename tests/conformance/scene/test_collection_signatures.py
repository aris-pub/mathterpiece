"""Conformance tests of the rule collection-signatures (docs/spec/scene.md)."""

from ._shared import (
    FRAME,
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
    "(group g (clip (rect w)) (circle c)) ## (real|none v g.clip.x)",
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

    def test_the_default_of_clip(self):
        same_meaning(scene("(group g (circle c))"), scene("(group g (clip none) (circle c))"))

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

    @pytest.mark.parametrize("head", ["group", "row", "column"])
    def test_defaults_holds_at_least_one_item(self, head):
        accepted(scene(f"({head} g (defaults (fill #'ff0000')) (circle c))"))
        compile_error(scene(f"({head} g (defaults) (circle c))"))

    def test_a_group_takes_no_pointer_events(self):
        compile_error(scene("(group g (pointer-events false) (circle c))"))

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


def read_of(d: dict, name: str) -> list:
    """The expression of a bound variable of a .mtpc."""
    return obj(d, name)["value"]["bound"]


@rule("collection-signatures")
class TestTheAttributesOfACollection:
    """gap, align, fixed-size and clip belong to the collection, not to its members."""

    @pytest.mark.parametrize("head", ["row", "column"])
    def test_a_read_of_gap_and_align(self, head):
        align = "top" if head == "row" else "left"
        d = mtpc(
            scene(f"({head} w (gap 2) (align '{align}') (circle c) (circle e))")
            + " (real v w.gap) (string u w.align)"
        )
        w = d["names"]["w"]
        assert obj(d, "w")["attrs"]["gap"]["free"] == 2
        assert obj(d, "w")["attrs"]["align"]["free"] == align
        assert read_of(d, "v") == ["read", "real", w, "gap", None]
        assert read_of(d, "u")[2:4] == [w, "align"]

    def test_the_places_of_the_members_follow_the_gap_and_the_align(self):
        d = mtpc(scene("(row w (gap 2) (circle c) (circle e))"))
        layout = obj(d, "w")["layout"]
        w = d["names"]["w"]
        assert [w, "gap"] in layout["gap"]["deps"]
        assert [w, "align"] in layout["align"]["deps"]

    @pytest.mark.parametrize("attr, to", [("gap", "5"), ("align", "'bottom'")])
    def test_a_move_of_gap_and_align_writes_an_attribute_of_the_row(self, attr, to):
        d = mtpc(
            scene("(row w (gap 2) (circle c) (circle e))")
            + f" (button b (move w.{attr} (to {to}) (duration 0)))"
        )
        steps = d["objects"][obj(d, "b")["animation"]]["steps"]
        assert steps[1] == [d["names"]["w"], attr]
        assert attr in obj(d, "w")["attrs"]

    @pytest.mark.parametrize("given, fixed", [("(fixed-size true)", True), ("", False)])
    def test_a_read_of_fixed_size(self, given, fixed):
        src = scene(f"(group g {given} (circle c) (circle e))")
        assert value(src + " (bool v g.fixed-size)", "v") is fixed

    def test_a_read_of_clip(self):
        d = mtpc(
            scene("(group g (clip (rect cr (width 3))) (circle c) (circle e))")
            + " (real|none v g.clip.x)"
        )
        real_or_none = {"union": ["real", "none"]}
        assert read_of(d, "v") == ["read", real_or_none, d["names"]["cr"], "x", None]

    def test_a_read_of_an_attribute_that_only_some_shapes_of_a_clip_have(self):
        src = scene("(group g (clip (rect cr (width 3))) (circle c) (circle e))")
        compile_error(src + " (real|none v g.clip.width)")

    def test_a_read_of_no_clip(self):
        src = scene("(group g (circle c) (circle e))")
        assert value(src + " (shape|none v g.clip)", "v") is None
