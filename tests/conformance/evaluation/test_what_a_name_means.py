"""Conformance tests of the rule what-a-name-means (docs/spec/evaluation.md)."""

from ._shared import accepted, compile_error, mtpc, obj, rule, value


@rule("what-a-name-means")
class TestWhatANameMeans:
    def test_a_name_in_an_expression_gives_the_value_that_it_holds(self):
        assert value("(real a const@3) (real v (* 2 a))", "v") == 6

    def test_a_name_as_a_target_means_the_container(self):
        target = "(button b (move a (to 1) (duration 0)))"
        accepted("(real a 1) " + target)
        # A const container cannot be written to, so the name as a target is refused.
        compile_error("(real a const@1) " + target)

    def test_a_target_that_may_be_none_means_a_container_of_its_declared_type(self):
        # t-3 is none while n is below 4, and the container t-3 is a real.
        src = (
            "(int n 4 (>= 0) (<= 5)) (foreach i n (real @'t-{i}' 0))"
            " (button b (move t-3 (to %s)))"
        )
        accepted(src % "1")
        compile_error(src % "none")

    def test_the_left_side_of_a_guard_means_the_container(self):
        # t-3 is none while n is below 4, and the left side of the guard is the container t-3.
        src = (
            "(real k 1) (int n 4 (>= 0) (<= 5)) (foreach i n (real @'t-{i}' 0))"
            " (button b (move t-3 (to 2)) %s)"
        )
        out = mtpc(src % "(<= t-3 1)")
        assert obj(out, "b")["conditions"] == [
            {
                "target": [out["names"]["t-3"], None],
                "op": "<=",
                "limit": {"free": 1, "type": "real"},
            }
        ]
        accepted(src % "(> t-3 k)")
        # A limit that may be none is still refused.
        compile_error(src % "(<= k t-3)")
