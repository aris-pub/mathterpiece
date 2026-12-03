"""Conformance tests of the rule check-bodies-once (docs/spec/compiler-runtime.md)."""

from ._shared import (
    RAND,
    REJECTION,
    accepted,
    compile_error,
    in_folder,
    mtpc,
    obj,
    pytest,
    rule,
)


@rule("check-bodies-once")
class TestProveBodiesOnce:
    def test_a_motif_body_is_proved_for_every_value_of_its_parameters(self):
        compile_error("(motif dot ((real k)) (circle_ (r (/ 1 k))))")

    def test_a_constraint_leaves_out_the_other_values(self):
        accepted("(motif dot ((real k 1 (>= 1))) (circle_ (r (/ 1 k))))")

    def test_a_function_body_is_proved_with_no_call(self):
        compile_error("(func[real] f ((real x)) (/ 1 x))")

    def test_an_imported_motif_is_proved_in_its_file(self, tmp_path):
        lib = {"lib.mtp": "(motif dot ((real k)) (circle_ (r (/ 1 k))))\n"}
        with pytest.raises(REJECTION):
            in_folder(tmp_path, lib, "(import lib)\n")

    def test_a_foreach_body_is_proved_once_for_its_range(self):
        d = mtpc("(scene s (foreach i 3 (circle @'c{i}' (r (or? (/ 1 i) 1)))))")
        assert obj(d, "c0")["attrs"]["r"]["free"] == 1

    def test_a_foreach_body_that_is_safe_for_only_some_copies_is_an_error(self):
        compile_error("(scene s (foreach i 3 (circle_ (r (/ 1 i)))))")
        accepted("(scene s (foreach i (range 1 4) (circle_ (r (/ 1 i)))))")

    @pytest.mark.parametrize(
        "item",
        [
            "(dot @'d{i}' (k (/ 1 i)))",
            "(dot @'d{i}' (k 'a'))",
            "(dot @'d{i}' (j 1))",
            "(dot @'d{i}' (pos [(rand 2 (- 1 i)) 0]))",
            "(real @'v{i}' i (>= 1))",
            "(real @'v{i}' 'a')",
        ],
    )
    def test_a_declaration_with_a_name_built_in_each_copy_is_checked(self, item):
        dot = RAND + "(rand-seed rs 1) (motif dot ((real k 1)) (circle_ (r 1))) "
        compile_error(dot + f"(scene s (foreach i 3 {item}))")

    def test_the_names_of_the_copies_do_not_make_a_call_known(self):
        down = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1))))) "
        accepted(down + "(foreach i 2 (int @'v{i}' (down (+ 300 i))))")
