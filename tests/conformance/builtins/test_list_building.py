"""Conformance tests of the rule list-building (docs/spec/builtins.md)."""

from hypothesis import given
from hypothesis import strategies as st

from ..support import examples
from ._shared import (
    NAMES,
    NEW_LISTS,
    XS,
    K,
    accepted,
    compile_error,
    has_type,
    pytest,
    range_is,
    rule,
    same_meaning,
    value,
    xfail,
)

INDEX = st.integers(-8, 8)


def literal(xs) -> str:
    return "{" + " ".join(map(str, xs)) + "}"


@rule("list-building")
class TestReversedAndSomes:
    @NAMES
    def test_reversed(self):
        assert value("(list[int] v (reversed {3 1 2}))", "v") == [2, 1, 3]
        assert value("(list[int] v (reversed (as list[int] {})))", "v") == []

    @NAMES
    def test_reversed_keeps_the_item_type(self):
        range_is(K, f"(. (reversed {XS}) 2)", 1, 3)

    def test_somes(self):
        assert value("(list[int] v (somes {1 none 2}))", "v") == [1, 2]
        assert value("(list[int] v (somes (as list[int|none] {none none})))", "v") == []

    def test_somes_takes_none_out_of_the_item_type(self):
        has_type(f"{K} (list[real|none] ys {{k none}})", "(somes ys)", "list[real]")


@rule("list-building")
class TestJoinedAndFlattened:
    @NEW_LISTS
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(joined {1 2} {3})", [1, 2, 3]),
            ("(joined {1 2})", [1, 2]),
            ("(joined {1} (as list[int] {}) {2 3} {4})", [1, 2, 3, 4]),
            ("(flattened {{1 2} {3}})", [1, 2, 3]),
            ("(flattened {{1 2} (as list[int] {}) {3 4}})", [1, 2, 3, 4]),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(list[int] v {expr})", "v") == expected

    @NEW_LISTS
    def test_their_types(self):
        has_type(K, f"(joined {XS} {{4}})", "list[real]")
        has_type(K, f"(flattened {{{XS} {{4}}}})", "list[real]")

    @NEW_LISTS
    def test_joined_takes_one_list(self):
        accepted("(list[int] v (joined {1}))")

    def test_joined_takes_lists_and_at_least_one(self):
        compile_error("(list[int] v (joined))")
        compile_error("(list[int] v (joined 1 2))")

    def test_flattened_takes_a_list_of_lists(self):
        compile_error("(list[int] v (flattened {1 2}))")


@rule("list-building")
class TestSlice:
    @NEW_LISTS
    @pytest.mark.parametrize(
        "expr, expected",
        [
            ("(slice {5 6 7 8} 1 3)", [6, 7]),
            ("(slice {5 6 7 8} -2 4)", [7, 8]),
            ("(slice {5 6 7 8} 2 10)", [7, 8]),
            ("(slice {5 6 7 8} -10 2)", [5, 6]),
            ("(slice {5 6 7 8} 3 1)", []),
            ("(slice {5 6 7 8} 0 0)", []),
        ],
    )
    def test_values(self, expr, expected):
        assert value(f"(list[int] v {expr})", "v") == expected

    @NEW_LISTS
    @examples(200)
    @given(st.lists(st.integers(0, 9), max_size=6), INDEX, INDEX)
    def test_slice_counts_a_negative_index_back_from_the_end(self, xs, a, b):
        src = f"(list[int] v (slice (as list[int] {literal(xs)}) {a} {b}))"
        assert value(src, "v") == xs[a:b]

    @NEW_LISTS
    def test_the_last_items_of_a_list(self):
        src = "(list[int] xs {5 6 7 8} (const)) (list[int] v (slice xs -2 xs.length))"
        assert value(src, "v") == [7, 8]

    @NEW_LISTS
    def test_its_type(self):
        has_type(K, f"(slice {XS} 0 2)", "list[real]")

    def test_from_and_to_are_ints(self):
        compile_error("(list[int] v (slice {5 6 7 8} 0.5 2))")
        compile_error("(list[int] v (slice {5 6 7 8} 1))")

    @xfail("mtp-08wd.24", "the parser does not read xs[a:b]")
    def test_brackets_are_slice(self):
        decls = "(list[int] xs {5 6 7 8})"
        same_meaning(f"{decls} (list[int] v xs[1:3])", f"{decls} (list[int] v (slice xs 1 3))")


@rule("list-building")
class TestDistinct:
    @NEW_LISTS
    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(list[int] v (distinct {1 2 1 3}))", [1, 2, 3]),
            ("(list[int] v (distinct {3 3 3}))", [3]),
            ("(list[list[int]] v (distinct {{1 2} {1 2} {2 1}}))", [[1, 2], [2, 1]]),
            (
                "(list[point] v (distinct {[0 1] [0 2] [1 1]} (key (fn p p.x))))",
                [(0, 1), (1, 1)],
            ),
            (
                "(list[int] v (distinct {1 -1 2 -2 3} (key (fn ((int k)) (abs k)))))",
                [1, 2, 3],
            ),
        ],
    )
    def test_values(self, src, expected):
        assert value(src, "v") == expected

    @NEW_LISTS
    def test_its_type(self):
        has_type(K, f"(distinct {XS})", "list[real]")
        has_type(K, f"(distinct {XS} (key (fn x (> x 1))))", "list[real]")


@rule("list-building")
class TestRepeated:
    @NEW_LISTS
    def test_values(self):
        assert value("(list[string] v (repeated 'a' 3))", "v") == ["a", "a", "a"]
        assert value("(list[int] v (repeated 1 0))", "v") == []

    @NEW_LISTS
    def test_its_type(self):
        has_type(K, "(repeated k 2)", "list[real]")

    def test_n_is_an_int_of_at_least_0(self):
        compile_error("(list[int] v (repeated 1 -1))")
        compile_error("(list[int] v (repeated 1 2.0))")
        compile_error("(int n 2) (list[int] v (repeated 1 n))")
