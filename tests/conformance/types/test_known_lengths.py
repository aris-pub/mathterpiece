"""Conformance tests of the rule known-lengths (docs/spec/types.md)."""

from ._shared import accepted, compile_error, pytest, rule


@rule("known-lengths")
class TestKnownLengths:
    @pytest.mark.parametrize(
        "src",
        [
            "(real a 1) (real v (. {a 0 1} 1))",
            "(list[real] xs {1 2 3} (length 3)) (real v (. xs 1))",
            "(real a 1) (list[real] xs {a 0 1}) (real v (. xs 1))",
            "(func f ((real a)) {a a}) (real b 1) (real v (. (f b) 1))",
            "(scene s (group g (circle c1 (r 1)) (circle c2 (r 2)))) (real v (. g.r 1))",
            "(real a 1) (list[list[real]] xs {{a 1} {2 a}}) (real v (. (. xs 0) 1))",
        ],
    )
    def test_an_item_of_a_list_of_known_length_is_never_none(self, src):
        accepted(src)

    def test_a_free_list_declared_with_no_length(self):
        compile_error("(list[real] xs {1 2 3}) (real v (. xs 1))")

    def test_an_if_whose_branches_have_the_same_known_length(self):
        accepted("(bool c true) (real a 1) (real v (. (if c {a 1} {2 a}) 1))")

    def test_an_if_whose_branches_have_the_same_length(self):
        accepted("(bool c true) (real v (. (if c {1 2} {3 4}) 1))")
        accepted("(bool c true) (list[real] w (if c {1 2} {3 4})) (real v w[1])")
        compile_error("(bool c true) (real v (. (if c {1 2} {3}) 1))")

    GROUPS = (
        "(scene s (group g (circle_ (r 1)) (circle_ (r 2)))"
        " (group h (foreach m OVER (circle_ (r 3))))) "
    )

    @pytest.mark.parametrize("over", ["g.members", "(reversed g.members)", "g.r", "2"])
    def test_the_members_that_a_foreach_makes_of_the_members_of_another_group(self, over):
        groups = self.GROUPS.replace("OVER", over)
        accepted(groups + "(real v h.members[1].r)")
        accepted(groups + "(list[real] xs (map h.members (fn p p.r))) (real v xs[1])")
        compile_error(groups + "(real v h.members[2].r)")
