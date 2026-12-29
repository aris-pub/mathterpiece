"""Conformance tests of the rule members (docs/spec/scene.md)."""

from ._shared import accepted, compile_error, ids, mtpc, obj, rule, value

NESTED = "(scene s (group g (circle a) (circle b)) (circle c))"


def _member_lists(d: dict) -> list:
    """The members of the scene and of each group of a .mtpc, as lists of ids."""
    return [o["members"] for o in d["objects"] if o["kind"] in COLLECTIONS]


COLLECTIONS = ("scene", "group", "row", "column")


@rule("members")
class TestMembers:
    def test_the_members_of_the_scene_and_of_a_group_in_the_order_of_the_source(self):
        d = mtpc(NESTED)
        assert obj(d, "s")["members"] == ids(d, "g", "c")
        assert obj(d, "g")["members"] == ids(d, "a", "b")

    def test_members_is_the_list_of_the_members(self):
        assert value(NESTED + " (int v s.members.length)", "v") == 2
        assert value(NESTED + " (int v g.members.length)", "v") == 2
        accepted(NESTED + " (list[shape] v g.members)")

    def test_a_member_is_read_by_its_index(self):
        assert value(NESTED + " (string v (. (. s 1) 'name'))", "v") == "c"
        assert value(NESTED + " (string v (. (. g 1) 'name'))", "v") == "b"

    def test_a_member_is_read_by_its_name(self):
        assert value(NESTED + " (string v (. (. g 'b') 'name'))", "v") == "b"

    def test_the_members_after_the_expand_step(self):
        d = mtpc("(scene s (circle a) (foreach i 3 (circle @'c-{i}')) (circle b))")
        assert obj(d, "s")["members"] == ids(d, "a", "c-0", "c-1", "c-2", "b")

    def test_a_shape_in_a_group_in_a_group_is_not_a_member_of_the_outer_group(self):
        src = "(scene s (group g (group h (circle c))))"
        assert value(src + " (int v g.members.length)", "v") == 1
        d = mtpc(src)
        assert obj(d, "g")["members"] == ids(d, "h")

    def test_each_shape_is_a_member_of_exactly_one_group_or_of_the_scene(self):
        d = mtpc(
            "(scene s (group g (circle a) (row r (circle b) (group h (rect c))))"
            " (column k (circle e)) (foreach i 2 (group @'q-{i}' (circle @'p-{i}'))))"
        )
        members = [m for ms in _member_lists(d) for m in ms]
        shapes = [i for i, o in enumerate(d["objects"]) if o["kind"] != "scene"]
        assert sorted(members) == shapes

    def test_the_shapes_of_a_motif_are_not_members(self):
        src = "(motif m () (circle c) (circle d)) (scene s (m mm) (circle e))"
        assert value(src + " (int v s.members.length)", "v") == 2
        d = mtpc(src)
        assert all(d["names"]["mm.c"] not in ms for ms in _member_lists(d))

    def test_a_shape_declared_with_a_motif_has_no_members(self):
        compile_error("(motif m () (circle c)) (scene s (m mm)) (int v mm.members.length)")

    def test_the_shape_of_a_clip_is_not_a_member(self):
        src = "(scene s (group g (clip (rect w)) (circle a)))"
        assert value(src + " (int v g.members.length)", "v") == 1
        d = mtpc(src)
        assert all(d["names"]["w"] not in ms for ms in _member_lists(d))

    def test_the_length_of_members_counts_the_copies_of_a_foreach(self):
        src = "(scene s (group g (circle a) (foreach k 3 (circle_ (r 1)))))"
        assert value(src + " (int v g.members.length)", "v") == 4
        accepted(src + " ((list[circle] (length 4)) v g.members)")
        compile_error(src + " ((list[circle] (length 2)) v g.members)")

    def test_a_copy_of_a_foreach_is_a_member_by_its_index_and_by_its_name(self):
        src = "(scene s (group g (foreach k 3 (circle @'c-{k}' (r 1)))))"
        accepted(src + " (real v g[2].r) (real w (. (. g 'c-1') 'r'))")
        accepted("(int i 0 (>= 0) (<= 2)) " + src + " (real v g[i].r)")
        accepted("((string (one-of 'c-0' 'c-1')) i 'c-0') " + src + " (real v g[i].r)")
        compile_error(src + " (real v g[3].r)")
        compile_error(src + " (real v (. (. g 'c-3') 'r'))")
        compile_error("(int i 0 (>= 0) (<= 3)) " + src + " (real v g[i].r)")

    def test_a_member_is_read_with_the_parameters_of_its_motif(self):
        motif = "(motif m ((string t 'a')) (circle c (r 1))) "
        for body in ("(m a) (m b)", "(foreach k 2 (m @'m-{k}'))"):
            src = motif + f"(int i 0 (>= 0) (<= 1)) (scene s (group g {body}))"
            accepted(src + " (string v g[0].t) (string w g[i].t)")
            compile_error(src + " (real v g[i].t)")
            compile_error(src + " (real v g[i].nothing)")
            accepted(src + " (canvas v s (foreach p g.members (on-click p (move p.t (to 'b')))))")


@rule("members")
class TestAShapeOfAMotif:
    def test_it_has_no_members(self):
        src = "(motif m () (circle c (r 1))) (scene s (m d1)) "
        accepted(src + "(real v d1.c.r)")
        compile_error(src + "(real v (. (. d1 0) 'r'))")
