"""Conformance tests of the rule declare-before-use (docs/spec/scope.md)."""

from ._shared import accepted, compile_error, rule


@rule("declare-before-use")
class TestDeclareBeforeUse:
    def test_a_canvas_comes_after_the_scene_in_its_body(self):
        compile_error("(canvas cv s) (scene s (circle c (r 1)))")
        accepted("(scene s (circle c (r 1))) (canvas cv s)")

    def test_an_exists_when_comes_after_its_shape(self):
        compile_error("(scene s (exists-when c true) (circle|none c (r 1)))")
        accepted("(scene s (circle|none c (r 1)) (exists-when c true))")


@rule("declare-before-use")
class TestMembersReadBeforeTheirDeclaration:
    def test_a_shape_that_reads_a_later_member_of_its_group(self):
        compile_error("(scene s (group g (circle c (r g.d.r)) (circle d)))")
        accepted("(scene s (group g (circle d) (circle c (r g.d.r))))")

    def test_a_shape_that_reads_a_later_item_of_the_scene(self):
        compile_error("(scene s (circle c (r s.d.r)) (circle d))")
        compile_error("(scene s (circle c (x s.k)) (real k 2))")
        accepted("(scene s (real k 2) (circle c (x s.k)))")

    def test_a_copy_of_a_foreach_reads_only_the_copies_before_it(self):
        src = (
            "(scene s (group g (foreach n 3"
            " (circle @'c-{{n}}' (x (if (= n {}) 1 (. (. g f'c-{{{}}}') 'x')))))))"
        )
        accepted(src.format(0, "(- n 1)"))
        compile_error(src.format(2, "(+ n 1)"))
