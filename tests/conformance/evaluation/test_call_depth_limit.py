"""Conformance tests of the rule call-depth-limit (docs/spec/evaluation.md)."""

from ._shared import accepted, compile_error, pytest, rule, value


@rule("call-depth-limit")
class TestCallDepthLimit:
    DOWN = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))\n"

    def test_a_short_chain_is_folded(self):
        assert value(self.DOWN + "(int v (down 10))", "v") == 10

    def test_a_chain_of_depth_256_is_folded(self):
        assert value(self.DOWN + "(int v (down 255))", "v") == 255

    def test_a_chain_deeper_than_256_is_a_compile_error(self):
        compile_error(self.DOWN + "(int v (down 256))")

    @pytest.mark.parametrize(
        "form",
        [
            "(int z 1) (int v (if (> z 0) (down 256) 1))",
            "(int z 1) (int v (+ z (down 256)))",
            "(int v (let ((q 256)) (down q)))",
            "(scene s (text_ f'{(down 256)}'))",
            "(list[int] v (map {256} (fn x (down x))))",
            "(foreach i 2 (int @'v{i}' (+ i (down 256))))",
        ],
    )
    def test_wherever_the_call_is_written(self, form):
        compile_error(self.DOWN + form)

    def test_a_call_that_reads_the_name_of_a_foreach_is_no_compile_error(self):
        accepted(self.DOWN + "(foreach i 2 (int @'v{i}' (down (+ 300 i))))")
