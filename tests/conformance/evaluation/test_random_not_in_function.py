"""Conformance tests of the rule random-not-in-function (docs/spec/evaluation.md)."""

from ._shared import RAND, compile_error, rule


@rule("random-not-in-function")
class TestRandomNotInFunction:
    def test_a_random_call_in_the_body_of_a_function(self):
        compile_error(RAND + "(rand-seed s 1) (func f ((real x)) (+ x (rand))) (real v (f 1))")

    def test_a_random_call_in_the_body_of_fn(self):
        compile_error(
            RAND + "(rand-seed s 1) (list[int] v (map {1 2} (fn ((int x)) (+ x (rand-int 1 6)))))"
        )
