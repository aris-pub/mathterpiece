"""Conformance tests of the rules constraints and parameters (docs/spec/types.md): the conditions
of a variable or of a parameter may be written inside its type or at its end, and mean the same."""

import pytest

from mathterpiece.errors import CompileError

from ..live import live
from ..support import mtpc

rule = pytest.mark.rule

# Each source with T, for a type and its conditions, and C, for the conditions after the value.
PLACES = {
    "a variable": "(T v 4 C)",
    "a variable with no value": "(T v C)",
    "a const variable": "(T v const@4 C)",
    "a bound variable": "(int k 2 (>= 1) (<= 3)) (T v (* 2 k) C)",
    "a variable of a record": "(record r (T v 4 C))",
    "a parameter of a function": "(func f ((T x 4 C)) (sqrt x)) (real a (f 9)) (real b (f))",
    "a parameter with no default": "(func f ((T x C)) (sqrt x)) (real a (f 9))",
    "a parameter of a motif": "(motif m ((T q 4 C)) (circle_ (r q))) (scene s (m a) (m b (q 9)))",
    "a const parameter": "(motif m ((T q const@4 C)) (circle_ (r q))) (scene s (m a))",
    "a parameter of a variant": "(variant m ((T q 4 C)) (circle_ (r q))) (scene s (m a (q 9)))",
    "a parameter of an animation": "(real k 0) (animation go ((T x 4 C)) (jump k x))",
}


def both(src: str, t: str, conditions: str) -> tuple[str, str]:
    inside = src.replace("(T ", f"(({t} {conditions}) ").replace(" C)", ")")
    at_the_end = src.replace("(T ", f"({t} ").replace(" C)", f" {conditions})")
    return inside, at_the_end


@rule("constraints", "parameters")
@pytest.mark.parametrize("place", PLACES)
class TestBothPlacesOfAConditionMeanTheSame:
    def test_the_compiled_file_is_the_same(self, place):
        inside, at_the_end = both(PLACES[place], "real", "(>= 0) (<= 10)")
        assert mtpc(inside) == mtpc(at_the_end)

    def test_a_value_that_breaks_the_condition_is_refused(self, place):
        for src in both(PLACES[place], "real", "(>= 0) (<= 3)"):
            if place == "a variable with no value":
                src += " (button b (jump v 4))"
            with pytest.raises(CompileError) as found:
                mtpc(src)
            # The error for an argument of a call gives its value and what the function needs.
            call = place == "a parameter with no default"
            said = "argument 1 of f is 9, and f needs it in 0 to 3" if call else "break"
            assert said in str(found.value), src


@rule("constraints")
class TestConditionsInBothPlacesAtOnce:
    def test_all_of_them_hold(self):
        page = live(
            "((real (>= 0)) v 4 (<= 10)) (slider s v (from -5) (to 20)) (button b (jump v 10))"
        )
        page.press("b")
        assert page["v"] == 10
        with pytest.raises(CompileError):
            mtpc("((real (>= 0)) v -1 (<= 10))")
        with pytest.raises(CompileError):
            mtpc("((real (>= 0)) v 11 (<= 10))")
