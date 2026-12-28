"""Conformance tests of the rule seed-variable (docs/spec/evaluation.md)."""

import pytest

from ._shared import RAND, accepted, compile_error, mtpc, rule


@rule("seed-variable")
class TestSeedVariable:
    def test_a_random_function_follows_its_seed(self):
        m = accepted(RAND + "(rand-seed a 1) (rand-seed b 2) (real v (rand 0 1 (seed b)))")
        assert (m.id("b"), None) in m.get("v").value.deps
        assert (m.id("a"), None) not in m.get("v").value.deps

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

    def test_a_seed_of_a_type_declared_as_rand_seed_is_written_as_a_seed(self):
        d = mtpc("(type roll rand-seed) (import rand rand) (roll a 1) (real z (rand 0 1))")
        (a,) = [o for o in d["objects"] if o["name"] == "a"]
        (z,) = [o for o in d["objects"] if o["name"] == "z"]
        assert a["type"] == "rand-seed"
        assert z["value"]["bound"][3][:2] == ["read", "rand-seed"]

    def test_a_variable_that_starts_at_the_value_of_another_is_a_seed(self):
        accepted(RAND + "(rand-seed s 1) (rand-seed t free@s) (real v (rand (seed t)))")


BLOB = (
    "(rand-seed dots 1) (int k 1)"
    " (motif blob ((rand-seed s 0)) (circle c (r 1) (x (rand 0 1 (seed s)))))"
)


@rule("seed-variable")
class TestASeedParameterOfAMotif:
    # A parameter is free, bound or const as a variable whose value is its argument (Rule
    # motif-shapes), and only a free variable of type rand-seed is a seed.
    @pytest.mark.parametrize("arg", ["", "(s 3)", "(s free@dots)", "(s free@(+ k 1))"])
    def test_a_free_parameter_is_a_seed(self, arg):
        accepted(RAND + BLOB + f" (scene sc (blob b {arg}))")

    def test_a_random_value_follows_the_parameter(self):
        d = mtpc(RAND + BLOB + " (scene sc (blob b (s 3)))")
        b, c = (next(i for i, o in enumerate(d["objects"]) if o.get("name") == n) for n in "bc")
        assert [b, "s"] in d["objects"][c]["attrs"]["x"]["deps"]

    @pytest.mark.parametrize("arg", ["(s dots)", "(s (+ k 1))", "(s const@3)", "(s const@k)"])
    def test_a_bound_or_const_parameter_is_not_a_seed(self, arg):
        compile_error(RAND + BLOB + f" (scene sc (blob b {arg}))")

    def test_a_const_default_is_not_a_seed(self):
        compile_error(
            RAND + BLOB.replace("(rand-seed s 0)", "(rand-seed s const@0)") + " (scene sc (blob b))"
        )

    def test_a_parameter_that_is_not_used_as_a_seed_may_be_bound(self):
        src = "(rand-seed dots 1) (motif m ((rand-seed s 0)) (circle c (r 1) (x s)))"
        accepted(RAND + src + " (scene sc (m b (s dots)))")


@rule("seed-variable")
class TestSeedOfAMotifParameter:
    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.134: the compiler accepts it")
    def test_a_motif_parameter_is_not_a_seed(self):
        compile_error(
            RAND + "(motif m ((rand-seed q 1)) (circle c (r (rand 0 1 (seed q)))))"
            " (scene s (m d)) (canvas v s)"
        )
