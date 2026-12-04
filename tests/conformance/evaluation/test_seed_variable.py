"""Conformance tests of the rule seed-variable (docs/spec/evaluation.md)."""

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
