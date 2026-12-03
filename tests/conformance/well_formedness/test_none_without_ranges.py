"""Conformance tests of the rule none-without-ranges (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    examples,
    given,
    int_var,
    pytest,
    rule,
    st,
)

RAND = "(import rand choice) (rand-seed sd 1) "
RANDS = "(import rand rand rand-int) (rand-seed sd 1) "


# A list of known length n that is bound, since it reads the free variable k.
def bound_list(n: int) -> str:
    return "(real k 1) (list[real] xs {" + " ".join(["k"] + ["1"] * (n - 1)) + "})"


def group(n: int) -> str:
    members = " ".join(f"(circle m{i} (r 1))" for i in range(n))
    return f"(scene s (group g {members}))"


def none_iff(decls: str, expr: str, may_be_none: bool, t: str = "real") -> None:
    """The type of expr includes none exactly when may_be_none."""
    accepted(f"{decls} ({t}|none v {expr})")
    if may_be_none:
        compile_error(f"{decls} ({t} v {expr})")
    else:
        accepted(f"{decls} ({t} v {expr})")


@rule("none-without-ranges")
class TestItemsAndMembers:
    @examples(50)
    @given(st.integers(1, 5), st.integers(-7, 6), st.integers(0, 4))
    def test_an_item_of_a_list_of_known_length(self, n, lo, w):
        hi = lo + w
        none_iff(
            bound_list(n) + " " + int_var("i", lo, hi), "xs[i]", not (-n <= lo and hi <= n - 1)
        )

    def test_an_item_of_a_list_whose_length_is_not_known(self):
        none_iff("(list[real] xs {1 2 3 4}) " + int_var("i", 0, 3), "xs[i]", True)

    def test_an_item_of_a_bound_list_of_four_items(self):
        none_iff("(real k 1) (list[real] xs {k 2 3 4}) " + int_var("f", 0, 3), "xs[f]", False)

    @examples(50)
    @given(st.integers(1, 4), st.integers(-6, 5), st.integers(0, 4))
    def test_a_member_of_a_group_by_an_int(self, n, lo, w):
        hi = lo + w
        none_iff(group(n) + " " + int_var("k", lo, hi), "g[k].r", not (-n <= lo and hi <= n - 1))

    def test_a_member_of_a_group_by_a_choice_of_its_names(self):
        arms = "(scene s (group arms (circle left (r 1)) (circle right (r 2))))"
        none_iff(
            "(type side string (one-of 'left' 'right')) (side sd 'left') " + arms,
            "arms[sd].r",
            False,
        )
        none_iff(
            "(type side string (one-of 'left' 'right' 'up')) (side sd 'left') " + arms,
            "arms[sd].r",
            True,
        )
        none_iff("(string sd 'left') " + arms, "arms[sd].r", True)


@rule("none-without-ranges")
class TestMinMaxAndChoice:
    @pytest.mark.parametrize("f", ["min", "max"])
    @pytest.mark.parametrize(
        "decls, args, may_be_none",
        [
            ("(real k 1)", "k 2", False),
            ("(list[real] xs {1 2})", "xs 3", False),
            ("(real k 1)", "{k 2}", False),
            ("(real k 1) (list[real] xs {k 2})", "xs", False),
            ("(list[real] xs {1 2})", "xs", True),
            ("(list[real] xs {1 2}) (list[real] ys {3})", "xs ys", True),
        ],
    )
    def test_min_and_max_without_key(self, f, decls, args, may_be_none):
        none_iff(decls, f"({f} {args})", may_be_none)

    @pytest.mark.parametrize("f", ["min", "max"])
    def test_min_and_max_with_key_on_a_list_of_known_length(self, f):
        none_iff(
            "(real k 1) (list[real] xs {k 2})", f"({f} xs (key (fn ((real x)) (abs x))))", False
        )

    @pytest.mark.parametrize("f", ["min", "max"])
    def test_min_and_max_with_key_on_a_list_whose_length_is_not_known(self, f):
        none_iff("(list[real] xs {1 2})", f"({f} xs (key (fn ((real x)) (abs x))))", True)

    def test_choice_on_a_list_of_known_length(self):
        none_iff(RAND + "(real k 1) (list[real] xs {k 2})", "(choice xs)", False)

    def test_choice_on_a_list_whose_length_is_not_known(self):
        none_iff(RAND + "(list[real] xs {1 2})", "(choice xs)", True)


@rule("none-without-ranges")
class TestAnEmptyList:
    """A literal list with no items has the known length 0, which is not above 0."""

    @pytest.mark.parametrize(
        "decls, expr",
        [
            ("", "(min {})"),
            ("", "(max {})"),
            ("", "(min {} {})"),
            ("", "(min {} (key (fn ((real x)) (abs x))))"),
            ("", "(max {} (key (fn ((real x)) (abs x))))"),
            (RAND, "(choice {})"),
            ("", "(. {} 0)"),
        ],
    )
    def test_its_minimum_maximum_choice_and_items_may_be_none(self, decls, expr):
        compile_error(f"{decls} (real v {expr})")

    def test_a_number_beside_it(self):
        accepted("(real k 1) (real v (min k {}))")

    def test_rand_int_whose_ends_never_cross(self):
        none_iff(RANDS, "(rand-int 1 6)", False, "int")
        none_iff(RANDS + "(int lo 1 (>= 0) (<= 2))", "(rand-int lo 3)", False, "int")

    def test_rand_int_whose_ends_may_cross(self):
        none_iff(RANDS + "(int lo 1 (>= 0) (<= 10))", "(rand-int lo 3)", True, "int")

    def test_rand_whose_ends_may_cross(self):
        none_iff(RANDS + "(real hi 1 (>= -1) (<= 1))", "(rand 0 hi)", True)
        none_iff(RANDS, "(rand)", False)
