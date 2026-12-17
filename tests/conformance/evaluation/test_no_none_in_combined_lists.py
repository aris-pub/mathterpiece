"""Conformance tests of the rule no-none-in-combined-lists (docs/spec/evaluation.md)."""

from ._shared import INVERSE, accepted, compile_error, pytest, rule

XS = "(list[real|none] xs {1 none -2}) "


@rule("no-none-in-combined-lists")
class TestNoNoneInCombinedLists:
    @pytest.mark.parametrize("f", ["sum", "min", "max", "count"])
    def test_the_items_of_a_collection_function(self, f):
        compile_error(INVERSE + f"(real v ({f} {{1 (f 0)}}))")

    def test_a_sum_of_the_items_that_are_not_none(self):
        accepted(INVERSE + "(real v (sum (somes {1 (f 0)})))")

    @pytest.mark.xfail(strict=True, reason="mtp-ydd4.7.120: the compiler accepts it")
    def test_sorted_on_a_list_whose_items_may_be_none(self):
        compile_error(XS + "(list[real|none] ys (sorted xs (fn ((real x)) x)))")

    def test_sorted_on_the_items_that_are_not_none(self):
        accepted(XS + "(list[real] ys (sorted (somes xs) (fn ((real x)) x)))")
