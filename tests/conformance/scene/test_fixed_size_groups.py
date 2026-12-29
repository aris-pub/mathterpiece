"""Conformance tests of the rule fixed-size-groups (docs/spec/scene.md).

The runtime draws a fixed-size group in pixels, so these tests check what the compiler accepts for
fixed-size, and what it writes in the .mtpc for the runtime."""

from ._shared import accepted, compile_error, mtpc, obj, rule, scene


@rule("fixed-size-groups")
class TestFixedSizeGroups:
    def test_a_fixed_size_group(self):
        d = mtpc(scene("(group g (fixed-size true) (circle c (x 10) (r 6)))"))
        assert obj(d, "g")["attrs"]["fixed-size"]["const"] is True

    def test_a_group_that_is_not_fixed_size(self):
        d = mtpc(scene("(group g (fixed-size false) (circle c))"))
        assert not obj(d, "g").get("fixed-size", False)

    def test_fixed_size_known_when_compiling(self):
        d = mtpc("(bool b const@true) " + scene("(group g (fixed-size b) (circle c))"))
        assert obj(d, "g")["attrs"]["fixed-size"]["const"] is True
        accepted(scene("(group g (fixed-size (= 1 1)) (circle c))"))

    def test_no_writer_writes_fixed_size(self):
        compile_error(
            scene("(group g (fixed-size true) (circle c (r 1)))")
            + " (button b (move g.fixed-size (to false) (duration 0)))"
        )

    def test_fixed_size_known_only_while_drawing(self):
        compile_error("(bool b true) " + scene("(group g (fixed-size b) (circle c))"))

    def test_a_fixed_size_group_in_a_fixed_size_group(self):
        compile_error(scene("(group g (fixed-size true) (group h (fixed-size true) (circle c)))"))

    def test_a_fixed_size_group_at_any_depth(self):
        compile_error(
            scene("(group g (fixed-size true) (group h (row k (fixed-size true) (circle c))))")
        )
        compile_error(
            "(motif m () (group k (fixed-size true) (circle c))) "
            + scene("(group g (fixed-size true) (m mm))")
        )

    def test_a_fixed_size_group_by_a_default(self):
        compile_error(
            scene(
                "(group g (fixed-size true) (group h (defaults (fixed-size true)) (group k"
                " (circle c))))"
            )
        )

    def test_a_group_that_is_not_fixed_size_in_a_fixed_size_group(self):
        accepted(scene("(group g (fixed-size true) (group h (fixed-size false) (circle c)))"))

    def test_two_fixed_size_groups_side_by_side(self):
        accepted(
            scene("(group g (fixed-size true) (circle c)) (group h (fixed-size true) (circle d))")
        )
