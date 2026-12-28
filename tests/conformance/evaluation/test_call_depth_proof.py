"""Conformance tests of the rule call-depth-proof (docs/spec/evaluation.md)."""

from ._shared import accepted, compile_error, pytest, rule

DOWN = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))\n"


@rule("call-depth-proof")
class TestCallDepthProof:
    @pytest.mark.parametrize(
        "form",
        [
            "(int n 3 (>= 0) (<= 255)) (int d (down n))",
            "(foreach i 2 (int @'v{i}' (down (+ 200 i))))",
            "(func[int] twice (((int (<= 100)) k)) (down (* 2 k)))"
            " (int n 3 (<= 100)) (int d (twice n))",
        ],
    )
    def test_a_call_that_stays_within_the_limit(self, form):
        accepted(DOWN + form)

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.143: the compiler accepts it")
    @pytest.mark.parametrize(
        "form",
        [
            "(int n 3) (int d (down n))",
            "(int n 3 (>= 0) (<= 256)) (int d (down n))",
            "(foreach i 2 (int @'v{i}' (down (+ 300 i))))",
            "(func[int] twice ((int k)) (down (* 2 k))) (int n 3 (<= 100)) (int d (twice n))",
        ],
    )
    def test_a_call_that_may_go_deeper_than_the_limit(self, form):
        compile_error(DOWN + form)
