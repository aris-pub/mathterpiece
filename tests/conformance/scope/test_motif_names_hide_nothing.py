"""Conformance tests of the rule motif-names-hide-nothing (docs/spec/scope.md)."""

from ._shared import CompileError, accepted, compile_error, free, in_folder, mtpc, pytest, rule


@rule("motif-names-hide-nothing")
class TestMotifNamesHideNothing:
    @pytest.mark.parametrize(
        "src",
        [
            "(real c 1) (motif m () (circle c (r 1)))",
            "(real k 1) (motif m () (real k 2) (circle c (r k)))",
        ],
    )
    def test_a_member_named_like_a_top_level_name_is_an_error(self, src):
        compile_error(src)

    def test_a_member_named_like_a_name_imported_by_name_is_an_error(self, tmp_path):
        lib = {"lib.mtp": "(real ink const@3)\n"}
        with pytest.raises(CompileError):
            in_folder(tmp_path, lib, "(import lib ink)\n(motif m () (circle ink (r 1)))\n")

    def test_a_motif_in_an_imported_file(self, tmp_path):
        lib = {"lib.mtp": "(real ink const@3)\n(motif m () (circle ink (r 1)))\n"}
        with pytest.raises(CompileError):
            in_folder(tmp_path, lib, "(import lib)\n")

    def test_a_file_imported_whole_gives_only_its_own_name(self, tmp_path):
        lib = {"lib.mtp": "(real ink const@3)\n"}
        in_folder(tmp_path, lib, "(import lib)\n(motif m () (circle ink (r 1)))\n")

    def test_two_motifs_and_the_scene_may_each_have_a_member_c(self):
        accepted(
            "(motif m () (circle c (r 1))) (motif n () (circle c (r 2)))"
            " (scene s (circle c (r 1)) (m a) (n b))"
        )

    def test_a_let_name_in_the_body_hides_a_top_level_name(self):
        src = "(real k const@3) (motif m () (let ((k 1)) (circle c (r k)))) (scene s (m d))"
        assert free(mtpc(src), "d.c", "r") == 1

    @pytest.mark.parametrize(
        "src",
        [
            "(real c-0 1) (motif m () (foreach i 2 (circle @'c-{i}' (r 1))))",
            "(real c-0 1) (motif m () (circle (name (concat 'c' '-0')) (r 1)))",
            "(foreach i 2 (real @'c-{i}' 1)) (motif m () (circle c-0 (r 1)))",
            "(foreach i 2 (real @'c-{i}' 1)) (motif m () (foreach i 2 (circle @'c-{i}' (r 1))))",
            "(real c-0 1) (motif m () (foreach i 2 (real @'c-{i}' const@i)))",
        ],
    )
    def test_a_name_built_from_values(self, src):
        compile_error(src)
        accepted(src.replace("c-", "d-", 1))

    def test_a_name_declared_after_the_motif(self):
        accepted("(motif m () (foreach i 2 (circle @'c-{i}' (r 1)))) (real c-0 1)")

    @pytest.mark.parametrize(
        "member", ["(circle c-0 (r 1))", "(foreach i 2 (circle @'c-{i}' (r 1)))"]
    )
    @pytest.mark.parametrize("shape", ["(circle c-0 (r 1))", "(group g (circle c-0 (r 1)))"])
    def test_a_shape_of_the_scene_is_not_declared_at_the_top_level(self, shape, member):
        accepted(f"(scene s {shape}) (motif m () {member})")
        accepted(f"(scene s (foreach i 2 (circle @'c-{{i}}' (r 1)))) (motif m () {member})")

    def test_a_variable_of_the_scene_is_not_declared_at_the_top_level(self):
        accepted("(scene s (real v const@1) (circle c (r v))) (motif m () (circle v (r 1)))")
