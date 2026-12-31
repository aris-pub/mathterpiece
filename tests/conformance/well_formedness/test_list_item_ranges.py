"""Conformance tests of the rule list-item-ranges (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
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

    @pytest.mark.parametrize("index", [0, 1])
    def test_an_item_of_a_list_written_out_and_chosen_by_a_known_index(self, index):
        expr_range_is(real_var("k", 0, 1), f"(. {{k 5}} {index})", 0, 5)

    @pytest.mark.parametrize(
        "src",
        [
            "(list[nonneg] v (somes {j none}))",
            "(list[nonneg] v (somes {none 2 j}))",
            "(list[(int (>= 0))] v (somes {n none}))",
            "(list[nonneg] v (somes (reversed {j none})))",
            "(list[nonneg] v (joined (somes {j none}) {j}))",
            "(list[nonneg] v (joined {j} {1}))",
            "(list[nonneg] v (flattened {{j} {2}}))",
            "(list[nonneg] v (repeated j 3))",
            "(list[nonneg] v (map (somes {j none}) (fn q (sqrt q))))",
            "(list[nonneg|none] v {j none})",
            "(list[nonneg|none] v {1 none})",
            "(list[nonneg|none] v (let ((xs {j none})) xs))",
        ],
    )
    def test_an_item_that_is_none_leaves_the_range_of_the_other_items(self, src):
        accepted("(nonneg j 1) (int n 1 (>= 0)) " + src)

    @pytest.mark.parametrize(
        "src",
        [
            "(list[nonneg] v (somes {j k none}))",
            "(list[nonneg] v (somes {-1 none j}))",
            "(list[nonneg|none] v {k none})",
            "(list[nonneg|none] v {-1 none})",
            "(list[nonneg] v {j none})",
            # A list that a variable or an attribute holds keeps the none of its items.
            "(list[real|none] xs {j none}) (list[real] v xs)",
            "(list[real|none] xs {(if (> j 0) j none)}) (list[real] v xs)",
            "(record r (list[real|none] xs {j none})) (list[real] v r.xs)",
            "(list[real|none] xs {j none}) (real v xs[1])",
        ],
    )
    def test_an_item_outside_the_type_is_still_an_error(self, src):
        compile_error("(nonneg j 1) (real k 1) " + src)
