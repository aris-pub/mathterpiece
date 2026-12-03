"""Conformance tests of the rule spreads (docs/spec/scene.md)."""

from ._shared import accepted, compile_error, mtpc, obj, rule, scene, value, writes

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

    def test_an_attribute_that_the_group_has_is_not_a_spread(self):
        accepted(TWO + " (string v g.name)")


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
        ids = [d["names"]["d-0"], d["names"]["d-1"]]
        reads = [["read", "int", i, "face", None] for i in ids]
        assert obj(d, "v")["value"]["bound"] == ["list", {"list": "int"}, *reads]
