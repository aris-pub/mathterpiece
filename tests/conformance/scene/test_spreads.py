"""Conformance tests of the rule spreads (docs/spec/scene.md)."""

from ..live import live
from ._shared import accepted, compile_error, mtpc, obj, pytest, rule, scene, value, writes

TWO = scene("(group g (circle a (r 1)) (circle b (r 2)))")

NESTED = scene("(group h (circle a (r 1)) (group k (circle b (r 2))))")

MIXED = scene("(group g (circle a (r 1)) (rect b))")


@rule("spreads")
class TestSpreads:
    def test_a_read_is_the_list_of_the_attribute_of_each_member(self):
        accepted(TWO + " (list[real] v g.r)")
        assert value(TWO + " (int v g.r.length)", "v") == 2

    def test_a_member_with_no_such_attribute_gives_none(self):
        accepted(MIXED + " (list[real|none] v g.r)")
        assert value(MIXED + " (int v g.r.length)", "v") == 2

    def test_a_member_with_no_such_attribute_makes_the_type_include_none(self):
        compile_error(MIXED + " (list[real] v g.r)")

    def test_a_member_that_is_a_group_gives_its_own_spread(self):
        assert value(NESTED + " (int v h.r.length)", "v") == 2

    def test_a_write_to_each_shape_in_the_group(self):
        accepted(TWO + writes("g.r", "3", "g"))
        accepted(TWO + writes("g.fill", "#'ff0000'", "g"))

    def test_a_write_to_the_shapes_in_a_group_in_the_group(self):
        accepted(NESTED + writes("h.r", "3", "h"))

    def test_a_write_to_the_shapes_of_a_group_that_may_be_none(self):
        accepted(TWO.replace("group", "group|none") + writes("g.r", "3", "g"))
        motif = "(motif m () (circle c)) " + scene("(m|none g)")
        accepted(motif + writes("g.opacity", "0", "g"))

    def test_an_attribute_that_the_group_has_is_not_a_spread(self):
        accepted(TWO + " (string v g.name)")

    def test_an_attribute_that_only_the_scene_has(self):
        compile_error(TWO + " (color|none v g.background)")
        compile_error(TWO + " (list[color|none] v g.background)")


DIE = "(motif die ((int face 1) (string mark 'a')) (circle c (x face))) "


def made(count: str, shape: str = "(circle @'c-{k}' (r 1))") -> str:
    return scene(f"(group g (foreach k {count} {shape}))")


@rule("spreads")
class TestSpreadsOverCopies:
    """The members after the expand step (Rule members) are those that a spread reads."""

    def test_the_copies_of_a_foreach_are_members(self):
        accepted(made("3") + " (list[real] v g.r) (real w (sum g.r))")
        assert value(made("3") + " (int v g.r.length)", "v") == 3
        assert value(made("{4 5}") + " (int v g.r.length)", "v") == 2

    def test_the_copies_of_a_foreach_with_no_name_are_members(self):
        assert value(made("3", "(circle_ (r 1))") + " (int v g.r.length)", "v") == 3

    def test_a_copy_with_no_such_attribute_gives_none(self):
        src = scene("(group g (rect b) (foreach k 2 (circle @'c-{k}' (r 1))))")
        accepted(src + " (list[real|none] v g.r)")
        compile_error(src + " (list[real] v g.r)")
        assert value(src + " (int v g.r.length)", "v") == 3

    def test_no_copy_has_the_attribute(self):
        compile_error(made("3") + " (list[real] v g.width)")

    def test_copies_in_a_foreach_in_a_foreach_and_in_a_let(self):
        shape = "(let ((j 2)) (foreach i j (circle @'c-{k}-{i}' (r 1))))"
        assert value(made("3", shape) + " (int v g.r.length)", "v") == 6
        assert value(made("3", "(foreach i k (circle_ (r 1)))") + " (int v g.r.length)", "v") == 3

    def test_a_group_that_a_foreach_makes(self):
        src = scene("(foreach i 2 (group @'g-{i}' (foreach k (+ i 1) (circle_ (r 1)))))")
        accepted(src + " (list[real] v g-0.r) (list[real] w g-1.r)")
        compile_error(src + " (list[real] v g-0.width)")

    def test_a_parameter_of_the_motif_of_the_copies(self):
        src = DIE + scene("(group g (foreach k 3 (die @'d-{k}')))")
        accepted(src + " (list[int] v g.face) (int w (sum g.face)) (list[string] t g.mark)")
        compile_error(src + " (list[string] v g.face)")
        compile_error(src + " (list[real] v g.nothing)")

    def test_a_copy_that_may_be_none_gives_none(self):
        src = "(int n 2 (>= 1) (<= 3)) " + made("n")
        accepted(src + " (list[real|none] v g.r) (real w (sum (somes g.r)))")
        compile_error(src + " (list[real] v g.r)")
        assert value(src + " (int v g.r.length)", "v") == 3

    def test_a_shape_that_may_be_none_gives_none(self):
        src = "(bool on true) " + scene("(group g (circle|none a (r 1)) (exists-when a on))")
        accepted(src + " (list[real|none] v g.r)")
        compile_error(src + " (list[real] v g.r)")

    def test_a_write_to_the_copies(self):
        accepted(made("3") + writes("g.r", "3", "g"))

    def test_the_type_of_each_read(self):
        src = DIE + scene("(group g (foreach k 2 (die @'d-{k}')))") + " (list[int] v g.face)"
        d = mtpc(src)
        # The .mtpc holds the spread, and not a list of reads (Rule mtpc-expressions).
        group = ["object", {"object": "group"}, d["names"]["g"]]
        assert obj(d, "v")["value"]["bound"] == ["spread", {"list": "int"}, group, "face"]


ONLY_GROUPS = [
    "(group h (group k (circle b (r 2))))",
    "(column h (row k (circle b (r 2))))",
    "(group h (row k (circle b (r 2))) (column m (circle c (r 3))))",
    "(group h (group k (group m (circle b (r 2)))))",
    "(group h (group k (rect a) (circle b (r 2))))",
]


@rule("spreads")
class TestGroupsInGroups:
    def test_a_read_of_a_group_in_a_group_is_a_list_in_a_list(self):
        accepted(NESTED + " (list[real|list[real]] v h.r)")
        compile_error(NESTED + " (list[real|none] v h.r)")
        src = scene("(group h (group k (circle b (r 2))))")
        accepted(src + " (list[list[real]] v h.r)")
        accepted(src + " (real v h.r[0][0])")

    def test_the_value_of_the_read(self):
        src = NESTED.replace("(r 1)", "(r const@1)").replace("(r 2)", "(r const@2)")
        assert value(src + " (list[real|list[real]] v const@h.r)", "v") == [1, [2]]
        assert value(src + " (real|list[real] v const@h.r[0])", "v") == 1

    def test_the_read_in_the_mtpc(self):
        d = mtpc(NESTED + " (list[real|list[real]] v h.r)")
        bound = obj(d, "v")["value"]["bound"]
        assert (bound[0], bound[2][2], bound[3]) == ("spread", d["names"]["h"], "r")
        assert live(NESTED + " (list[real|list[real]] v h.r)")["v"] == [1, [2]]

    def test_a_group_with_no_such_shape_gives_none_in_the_mtpc(self):
        src = scene("(group h (circle a (r 1)) (group k (rect b)))")
        assert obj(mtpc(src + " (list v h.r)"), "v")["value"]["bound"][0] == "spread"
        assert live(src + " (list v h.r)")["v"] == [1, None]

    @pytest.mark.parametrize("group", ONLY_GROUPS)
    def test_a_group_with_the_attribute_only_in_its_groups(self, group):
        accepted(scene(group) + " (list v h.r)")
        accepted(scene(group) + writes("h.r", "3", "h"))
        accepted(scene(group) + writes("h.fill", "#'ff0000'", "h"))

    @pytest.mark.parametrize("group", ONLY_GROUPS)
    def test_no_shape_at_any_depth_has_the_attribute(self, group):
        compile_error(scene(group) + " (list v h.x1)")
        compile_error(scene(group) + " (list v h.nope)")
        compile_error(scene(group) + writes("h.x1", "3", "h"))

    @pytest.mark.parametrize("group", ONLY_GROUPS)
    def test_the_value_written_has_the_type_of_the_attribute_of_the_shapes(self, group):
        compile_error(scene(group) + writes("h.r", "'a'", "h"))
        compile_error(scene(group) + writes("h.fill", "3", "h"))

    @pytest.mark.parametrize("group", ONLY_GROUPS)
    def test_every_shape_that_is_written_must_be_free(self, group):
        bound = "(real q 4 (>= 0)) " + scene(group).replace("(r 2)", "(r (* 2 q))")
        compile_error(bound + writes("h.r", "3", "h"))

    def test_the_position_of_a_group_in_a_group(self):
        src = scene("(group h (group k (circle b (r 2) (x 1))))")
        accepted(src + " (list[list[real]] v h.x) (list[list[point]] w h.pos)")

    def test_a_motif_in_a_group(self):
        src = "(motif gg () (group u (circle f (r 1) (fill #'ff0000')))) "
        src += scene("(group h (gg a) (group k (gg b)))")
        accepted(src + writes("h.fill", "#'00ff00'", "h"))
        accepted(src + " (list v h.fill)")
        compile_error(src + writes("h.r", "3", "h"))
        compile_error(src + " (list v h.x1)")

    def test_a_motif_whose_body_lacks_the_attribute(self):
        src = "(motif gg () (line f (from [0 0]) (to [1 1]))) " + scene("(group h (gg a))")
        compile_error(src + writes("h.r", "1", "h"))
        compile_error(src + " (list v h.r)")
        accepted(src + writes("h.fill", "#'00ff00'", "h"))

    def test_a_copy_with_groups(self):
        src = scene("(group h (foreach k 2 (group @'g-{k}' (circle_ (r (+ k 1))))))")
        accepted(src + " (list[list[real]] v h.r)")
        accepted(src + writes("h.r", "3", "h"))

    @pytest.mark.parametrize("attr", ["r", "opacity"])
    @pytest.mark.parametrize("group", ONLY_GROUPS[:4])
    def test_a_slider_writes_the_shapes_of_a_group_in_a_group(self, group, attr):
        accepted(scene(group) + f" (slider t h.{attr} (from 0) (to 1))")

    def test_a_slider_writes_the_shapes_beside_a_group(self):
        d = mtpc(NESTED + " (slider t h.opacity (from 0) (to 1))")
        assert obj(d, "t")["target"] == [[d["names"][name], "opacity"] for name in ("a", "b")]
        compile_error(NESTED + " (slider t h.x1 (from 0) (to 1))")
        compile_error(NESTED + " (slider t h.fill (from 0) (to 1))")


@rule("spreads")
class TestLength:
    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    @pytest.mark.parametrize("read", ["(real n g.length)", "(int n g.length)", "(list n g.length)"])
    def test_a_group_whose_members_have_no_length(self, kind, read):
        compile_error(scene(f"({kind} g (circle a (r 1)) (circle b (r 2)))") + " " + read)

    def test_the_scene_has_no_length(self):
        compile_error(scene("(circle a (r 1))") + " (int n s.length)")

    def test_the_length_of_the_members(self):
        accepted(TWO + " (int n g.members.length)")

    def test_a_member_named_length(self):
        accepted(scene("(group g (circle length (r 1)))") + " (real n g.length.r)")

    def test_a_motif_with_the_attribute_length(self):
        src = "(motif m ((real length 2)) (circle a (r 1))) " + scene("(group g (m x) (m y))")
        accepted(src + " (list[real] n g.length)")
        d = mtpc(src + " (list[real] n g.length)")
        bound = obj(d, "n")["value"]["bound"]
        assert (bound[0], bound[2][2], bound[3]) == ("spread", d["names"]["g"], "length")
        assert live(src + " (list[real] n g.length)")["n"] == [2, 2]
