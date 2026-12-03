"""Conformance tests of the rule step-rejects-or-passes (docs/spec/compiler-runtime.md)."""

from ._shared import (
    FIGURE,
    RAND,
    compile_error,
    pytest,
    raw_mtpc,
    rule,
    schema_errors,
    syntax_error,
)


@rule("step-rejects-or-passes")
class TestStepRejectsOrPasses:
    def test_the_parse_step_rejects_with_a_syntax_error(self):
        syntax_error("(real k")

    def test_a_later_step_rejects_with_a_compile_error(self):
        compile_error("(real k j)")

    @pytest.mark.parametrize(
        "src",
        [
            "(real k 2) (real c const@k) (real x 1 (>= c))",
            "(real k 2) (scene s (circle c (r (+ 1 const@k))))",
            "(func g ((real x const@1)) x) (real a 2) (func[real] f ((real x)) (* a x))"
            " (real c (g (f 2)))",
            "(func g ((real x const@1)) x) (record p (real a 2)) (real c (g p.a))",
            "(func g ((list[real] x const@{1})) x) (real z 1)"
            " (list[real] xs (g (map {1 2} (fn x (* x z)))))",
            "(motif dot ((real k const@1)) (circle_ (r 1))) (real a 1) (scene s (dot d (k a)))",
            "(scene s) (real lo 1) (canvas v (zoom lo 2) s)",
            "(func[int] f ((int m)) (if (<= m 0) 0 (+ 1 (f (- m 1))))) (int v (f 256))",
            "(list[real] xs free@{1 2}) (scene s (foreach x xs (circle_ (r 1))))",
            "(scene s (foreach k 2 (circle @'d-{k}' (r 1))) (circle e (r d-2.r)))",
        ],
    )
    def test_the_rewrite_or_the_prove_step_makes_every_compile_error(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            FIGURE,
            RAND + "(rand-seed s 1) (real v (rand))",
            "(real k 0) (button b (move k (to 1) (duration 1)))",
        ],
    )
    def test_an_accepted_source_gives_a_valid_mtpc(self, src):
        assert schema_errors(raw_mtpc(src)) == []
