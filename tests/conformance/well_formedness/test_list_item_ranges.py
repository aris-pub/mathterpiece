"""Conformance tests of the rule list-item-ranges (docs/spec/well-formedness.md)."""

from ._shared import (
    ITEM_BY_INDEX,
    accepted,
    examples,
    expr_range_is,
    given,
    int_var,
    pytest,
    range_is,
    real_var,
    rule,
    st,
)

SMALL = st.integers(-6, 6)
WIDTH = st.integers(0, 6)


@rule("list-item-ranges")
class TestListItemRanges:
    @examples(30)
    @given(SMALL, WIDTH, SMALL, WIDTH, st.integers(0, 1))
    def test_every_item_has_the_range_of_all_the_items(self, lo1, w1, lo2, w2, index):
        decls = real_var("k", lo1, lo1 + w1) + " " + real_var("j", lo2, lo2 + w2)
        lo, hi = min(lo1, lo2), max(lo1 + w1, lo2 + w2)
        expr_range_is(decls, f"(let ((xs {{k j}})) (. xs {index}))", lo, hi)

    def test_a_known_item_counts_with_its_value(self):
        expr_range_is(real_var("k", 0, 1), "(let ((xs {k 5})) (. xs 0))", 0, 5)

    def test_an_item_chosen_while_drawing(self):
        decls = real_var("k", 0, 1) + " " + int_var("i", 0, 1)
        expr_range_is(decls, "(let ((xs {k 5})) (. xs i))", 0, 5)

    def test_the_parameter_of_a_function_passed_to_map(self):
        range_is(
            real_var("k", 0, 1) + " (list[real] v (map {k 5} (fn ((real x)) (probe x))))", 0, 5
        )

    def test_the_name_of_a_foreach_over_the_list(self):
        src = real_var("k", 1, 2) + " (scene s (foreach x {k 3} (circle_ (r (probe x)))))"
        range_is(src, 1, 3)

    def test_the_items_of_a_list_that_a_variable_holds_meet_the_item_type(self):
        accepted(real_var("k", 0, 1) + " (list[(real (>= 0) (<= 5))] xs {k 5})")

    @ITEM_BY_INDEX
    @pytest.mark.parametrize("index", [0, 1])
    def test_an_item_of_a_list_written_out_and_chosen_by_a_known_index(self, index):
        expr_range_is(real_var("k", 0, 1), f"(. {{k 5}} {index})", 0, 5)
