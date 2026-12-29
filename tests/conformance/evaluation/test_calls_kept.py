"""Conformance tests of the values of known calls (docs/spec/evaluation.md): the compiler keeps the
value of a call for the next call with the same arguments, and the page cannot tell."""

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule


@rule("same-value-at-both-times")
class TestCallsWithTheSameArguments:
    def test_a_function_that_calls_itself_twice(self):
        page = live(
            "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)) (down (- m 1)))))"
            " (int v (down 100))"
        )
        assert int(page["v"]) == 2**100 - 1

    def test_zero_with_each_sign(self):
        page = live("(func f ((real x)) (fmt x)) (string a (f 0.0)) (string b (f -0.0))")
        assert page.values("a", "b") == [
            live(f"(string a (fmt {x}))")["a"] for x in ("0.0", "-0.0")
        ]


@rule("call-depth-limit")
class TestTheDepthOfAKeptCall:
    F = "(func[int] f ((int m)) (if (<= m 0) 0 (+ 1 (f (- m 1))))) "
    # The calls in the body of a recursive function are checked only from outside.
    F += "(func[int] g ((int m)) (if (> m 1000) (g 0) (f m))) "

    def test_a_kept_call_counts_with_its_whole_depth(self):
        # f of 255 needs a depth of 256, and g needs one more.
        assert live(self.F + "(int a (f 255)) (int b (g 254))").values("a", "b") == [255, 254]
        compile_error(self.F + "(int a (f 255)) (int b (g 255))")

    def test_a_call_of_a_kept_call(self):
        compile_error(self.F + "(int a (f 200)) (int b (f 300))")
