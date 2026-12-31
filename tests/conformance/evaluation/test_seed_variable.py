"""Conformance tests of the rule seed-variable (docs/spec/evaluation.md)."""

import pytest

from ..live import live
from ..support import dependencies
from ._shared import RAND, accepted, compile_error, mtpc, rule


@rule("seed-variable")
class TestSeedVariable:
    def test_a_random_function_follows_its_seed(self):
        m = accepted(RAND + "(rand-seed a 1) (rand-seed b 2) (real v (rand 0 1 (seed b)))")
        assert (m.id("b"), None) in dependencies(m)
        assert (m.id("a"), None) not in dependencies(m)

    def test_a_const_variable_is_not_a_seed(self):
        compile_error(RAND + "(rand-seed s const@3) (real v (rand))")

    def test_a_seed_is_any_int(self):
        accepted(RAND + "(rand-seed s -1) (real v (rand))")

    def test_with_several_seeds_a_random_function_names_one(self):
        compile_error(RAND + "(rand-seed a 1) (rand-seed b 2) (real v (rand))")

    def test_a_bound_variable_is_not_a_seed(self):
        compile_error(RAND + "(rand-seed s 1) (rand-seed t s) (real v (rand (seed t)))")
        compile_error(
            RAND + "(int k 1) (rand-seed s 1) (rand-seed t (+ k 1)) (real v (rand (seed t)))"
        )

    def test_a_parameter_of_a_function_is_not_a_seed(self):
        compile_error(
            RAND + "(rand-seed s 1) (func f ((rand-seed q)) (rand 0 1 (seed q))) (real v (f s))"
        )
        compile_error(
            RAND + "(rand-seed s 1) (list[real] v (map {1 2} (fn ((rand-seed q)) (rand (seed q)))))"
        )

    def test_a_call_in_a_function_uses_the_seed_that_it_names(self):
        page = live(
            RAND + "(rand-seed a 1) (rand-seed b 2)"
            " (func f ((int k)) (rand 0 1 (seed b))) (real v (f 1))"
        )
        before = page["v"]
        page["a"] = 3
        assert page["v"] == before
        page["b"] = 3
        assert page["v"] != before

    def test_a_seed_of_a_type_declared_as_rand_seed_is_written_as_a_seed(self):
        d = mtpc("(type roll rand-seed) (import rand rand) (roll a 1) (real z (rand 0 1))")
        (a,) = [o for o in d["objects"] if o["name"] == "a"]
        (z,) = [o for o in d["objects"] if o["name"] == "z"]
        assert z["value"]["bound"][4] == [d["objects"].index(a), None]

    def test_a_variable_that_starts_at_the_value_of_another_is_a_seed(self):
        accepted(RAND + "(rand-seed s 1) (rand-seed t free@s) (real v (rand (seed t)))")


BLOB = (
    "(rand-seed dots 1) (int k 1)"
    " (motif blob ((rand-seed s 0)) (circle c (r 1) (x (rand 0 1 (seed s)))))"
)


@rule("seed-variable")
class TestAParameterOfAMotif:
    @pytest.mark.parametrize("arg", ["", "(s 3)", "(s dots)", "(s free@dots)", "(s const@3)"])
    def test_it_is_not_a_seed(self, arg):
        compile_error(RAND + BLOB + f" (scene sc (blob b {arg}))")

    def test_it_may_be_read_as_a_number(self):
        src = "(rand-seed dots 1) (motif m ((rand-seed s 0)) (circle c (r 1) (x s)))"
        accepted(RAND + src + " (scene sc (m b (s dots)))")

    def test_the_body_uses_a_seed_of_the_file(self):
        src = "(rand-seed dots 1) (motif m () (circle c (r 1) (x (rand 0 1 (seed dots)))))"
        accepted(RAND + src + " (scene sc (m b))")
