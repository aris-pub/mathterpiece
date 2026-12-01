"""Conformance tests of the rule builtin-known-lengths (docs/spec/builtins.md).

A list of known length n is never none at an index from 0 to n - 1 (rule none-without-ranges), so
(real v (. L i)) is accepted for i below n, and is a compile error for i of n or more, and for
every i when L has no known length."""

from ._shared import (
    NAMES,
    NEW_LISTS,
    RANGE,
    K,
    known_length,
    no_known_length,
    pytest,
    rule,
)

# A list of known length 3 and one with no known length, neither known in the prove step: a free
# list declared with no length has none.
LISTS = f"{K} (list[real] xs {{k 1 2}}) (list[real] ys {{1 2 3}})"
N = "(int n 3 (>= 1) (<= 5))"
DOUBLE = "(fn x (* 2 x))"


@rule("builtin-known-lengths")
class TestBuiltinKnownLengths:
    @pytest.mark.parametrize(
        "expr, n",
        [
            (f"(map xs {DOUBLE})", 3),
            pytest.param("(sorted xs (fn x x))", 3, marks=NAMES),
            pytest.param("(reversed xs)", 3, marks=NAMES),
            ("(+ xs xs)", 3),
            ("(- xs {1 2 3})", 3),
            ("(* xs xs)", 3),
            ("(* 2 xs)", 3),
            pytest.param("(joined xs {1 2} xs)", 8, marks=NEW_LISTS),
            pytest.param("(repeated k 4)", 4, marks=NEW_LISTS),
            pytest.param("(slice xs 0 2)", 2, marks=NEW_LISTS),
            pytest.param("(slice xs -2 10)", 2, marks=NEW_LISTS),
        ],
    )
    def test_calls_with_a_known_length(self, expr, n):
        known_length(LISTS, expr, n)

    @pytest.mark.parametrize(
        "expr, n",
        [
            ("(range 0 3 (gap 1))", 3),
            ("(range 0 1 (num 5))", 5),
            ("(range 5 0 (gap -2))", 3),
            pytest.param("(range 0 4)", 4, marks=RANGE),
        ],
    )
    def test_a_call_of_range_known_in_the_prove_step(self, expr, n):
        known_length("", expr, n)

    @pytest.mark.parametrize(
        "decls, expr",
        [
            (LISTS, f"(map ys {DOUBLE})"),
            (LISTS, "(sorted ys (fn x x))"),
            (LISTS, "(reversed ys)"),
            (LISTS, "(where xs (fn x true))"),
            (LISTS, "(somes xs)"),
            (LISTS, "(distinct xs)"),
            (LISTS, "(flattened {xs xs})"),
            (LISTS, "(joined xs ys)"),
            (f"{LISTS} {N}", "(repeated k n)"),
            (f"{LISTS} {N}", "(slice xs 0 n)"),
            (LISTS, "(slice ys 0 2)"),
            (N, "(range 0 n (gap 1))"),
            (N, "(range 0 1 (num n))"),
        ],
    )
    def test_no_other_call_has_a_known_length(self, decls, expr):
        no_known_length(decls, expr)
