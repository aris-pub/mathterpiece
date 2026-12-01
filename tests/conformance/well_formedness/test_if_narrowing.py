"""Conformance tests of the rule if-narrowing (docs/spec/well-formedness.md)."""

from ._shared import (
    NARROWING,
    Fraction,
    accepted,
    assume,
    compile_error,
    examples,
    given,
    lit,
    math,
    pytest,
    range_is,
    rule,
    st,
)

OPS = ["=", "!=", "<", "<=", ">", ">="]

HOLDS = {
    "=": lambda n, c: n == c,
    "!=": lambda n, c: n != c,
    "<": lambda n, c: n < c,
    "<=": lambda n, c: n <= c,
    ">": lambda n, c: n > c,
    ">=": lambda n, c: n >= c,
}

# The comparison with N first that holds for the same values as (OP c N).
FLIPPED = {"=": "=", "!=": "!=", "<": ">", "<=": ">=", ">": "<", ">=": "<="}

# The comparison that holds where OP fails.
FAILS = {"=": "!=", "!=": "=", "<": ">=", "<=": ">", ">": "<=", ">=": "<"}

NEVER = "(func probe (((real (>= 1000)) x)) x) "

SMALL = st.integers(-6, 6)
WIDTH = st.integers(0, 6)


def function(t: str, lo, hi, cond: str, branch: str) -> str:
    """A function of n whose if runs (probe n) in the branch A or B, and n in the other."""
    a, b = ("(probe n)", "n") if branch == "A" else ("n", "(probe n)")
    return f"(func f ((({t} (>= {lit(lo)}) (<= {lit(hi)})) n)) (if {cond} {a} {b}))"


def int_part(lo: int, hi: int, op: str, c: int):
    held = [n for n in range(lo, hi + 1) if HOLDS[op](n, c)]
    return (min(held), max(held)) if held else None


def real_part(lo: float, hi: float, op: str, c: float):
    up, down = math.nextafter(c, math.inf), math.nextafter(c, -math.inf)
    if op == "<=":
        part = (lo, min(hi, c))
    elif op == "<":
        part = (lo, min(hi, down))
    elif op == ">=":
        part = (max(lo, c), hi)
    elif op == ">":
        part = (max(lo, up), hi)
    elif op == "=":
        part = (c, c)
    elif lo == hi == c:
        return None
    else:
        part = (up if lo == c else lo, down if hi == c else hi)
    return part if part[0] <= part[1] else None


def narrowed(t: str, lo, hi, cond: str, branch: str, part) -> None:
    """In the branch, n has the range part, and the branch never runs when part is None."""
    src = function(t, lo, hi, cond, branch)
    if part is None:
        accepted(NEVER + src)
    else:
        range_is(src, part[0], part[1], t)


@rule("if-narrowing")
class TestIntNarrowing:
    @NARROWING
    @examples(60)
    @given(SMALL, WIDTH, st.integers(-8, 8), st.sampled_from(OPS), st.sampled_from("AB"))
    def test_the_range_of_an_int_in_each_branch(self, lo, w, c, op, branch):
        hi = lo + w
        part = int_part(lo, hi, op if branch == "A" else FAILS[op], c)
        assume(part != (lo, hi))
        narrowed("int", lo, hi, f"({op} n {c})", branch, part)

    @NARROWING
    @examples(60)
    @given(SMALL, WIDTH, st.integers(-8, 8), st.sampled_from(OPS), st.sampled_from("AB"))
    def test_a_comparison_with_the_number_first(self, lo, w, c, op, branch):
        hi = lo + w
        flipped = FLIPPED[op]
        part = int_part(lo, hi, flipped if branch == "A" else FAILS[flipped], c)
        assume(part != (lo, hi))
        narrowed("int", lo, hi, f"({op} {c} n)", branch, part)

    @examples(40)
    @given(SMALL, WIDTH, st.integers(-8, 8), st.sampled_from(OPS))
    def test_a_branch_for_every_value_of_the_range(self, lo, w, c, op):
        hi = lo + w
        assume(int_part(lo, hi, op, c) == (lo, hi))
        range_is(function("int", lo, hi, f"({op} n {c})", "A"), lo, hi, "int")

    def test_not_equal_changes_the_range_only_at_its_ends(self):
        range_is(function("int", 0, 5, "(!= n 3)", "A"), 0, 5, "int")

    @NARROWING
    @pytest.mark.parametrize(
        "cond, branch, part",
        [
            ("(< n 3)", "A", (0, 2)),
            ("(< n 3)", "B", (3, 5)),
            ("(!= n 0)", "A", (1, 5)),
            ("(!= n 5)", "A", (0, 4)),
            ("(= n 0)", "B", (1, 5)),
            ("(> n 7)", "A", None),
            ("(<= n 5)", "B", None),
        ],
    )
    def test_examples_of_an_int_from_0_to_5(self, cond, branch, part):
        narrowed("int", 0, 5, cond, branch, part)

    @NARROWING
    def test_a_quotient_in_the_branch_where_the_divisor_is_not_0(self):
        accepted("(func[real] f (((int (>= 0) (<= 5)) k)) (if (= k 0) 0 (/ 1 k)))")


@rule("if-narrowing")
class TestRealNarrowing:
    @NARROWING
    @examples(60)
    @given(SMALL, WIDTH, st.integers(-12, 12), st.sampled_from(OPS), st.sampled_from("AB"))
    def test_the_range_of_a_real_in_each_branch(self, lo, w, c2, op, branch):
        lo, hi, c = float(lo), float(lo + w), c2 / 2
        assume(op not in ("=", "!=") or lo <= c <= hi)
        part = real_part(lo, hi, op if branch == "A" else FAILS[op], c)
        assume(part != (lo, hi))
        narrowed("real", lo, hi, f"({op} n {c!r})", branch, part)

    @NARROWING
    @pytest.mark.parametrize(
        "src",
        [
            "(func[real] f ((real x)) (if (> x 0) (sqrt x) 0))",
            "(func[real] f ((real x)) (if (> x 0) (/ 1 x) 0))",
            "(func[real] f ((real x)) (if (< 0 x) (/ 1 x) 0))",
            "(func[real] f ((real x)) (if (>= x 0) (sqrt x) 0))",
            "(func[real] f ((real x)) (if (<= x 0) 0 (log x)))",
        ],
    )
    def test_a_real_above_0_in_the_branch(self, src):
        accepted(src)

    @NARROWING
    def test_a_real_above_0_starts_at_the_next_binary64_number(self):
        range_is(function("real", -1.0, 1.0, "(> n 0)", "A"), 5e-324, 1.0)


@rule("if-narrowing")
class TestRatioNarrowing:
    @NARROWING
    @pytest.mark.parametrize(
        "cond, branch, part",
        [
            ("(< n 1/2)", "A", (Fraction(0), Fraction(1, 2))),
            ("(> n 1/2)", "A", (Fraction(1, 2), Fraction(1))),
            ("(= n 1/2)", "A", (Fraction(1, 2), Fraction(1, 2))),
            ("(> n 2)", "A", None),
        ],
    )
    def test_the_range_of_a_ratio_keeps_c(self, cond, branch, part):
        narrowed("ratio", Fraction(0), Fraction(1), cond, branch, part)

    def test_not_equal_leaves_the_range_of_a_ratio(self):
        range_is(function("ratio", Fraction(0), Fraction(1), "(!= n 0)", "A"), 0, 1, "ratio")


@rule("if-narrowing")
class TestRewritesNarrow:
    G = "(func g (((int (>= 1) (<= 5)) x)) x) "
    K = "((int (>= 0) (<= 5)) k)"

    @NARROWING
    @pytest.mark.parametrize(
        "body",
        [
            "(cond ((= k 0) 0) (else (g k)))",
            "(or? (when (> k 0) (g k)) 0)",
            "(and (> k 0) (> (g k) 2))",
            "(or (= k 0) (> (g k) 2))",
        ],
    )
    def test_cond_when_and_and_or(self, body):
        accepted(self.G + f"(func f ({self.K}) {body})")


@rule("if-narrowing")
class TestNoOtherConditionNarrows:
    G = "(func g (((int (>= 1) (<= 5)) x)) x) "
    K = "((int (>= 0) (<= 5)) k)"

    @pytest.mark.parametrize(
        "cond",
        [
            "(and (> k 0) (< k 3))",
            "(> (+ k 0) 0)",
            "(> k j)",
            "(not (= k 0))",
            "(> (* 2 k) 0)",
        ],
    )
    def test_a_condition_that_is_not_a_comparison_of_a_name_with_a_known_number(self, cond):
        compile_error(self.G + f"(func f ({self.K} ((int (>= 0) (<= 5)) j)) (if {cond} (g k) 1))")
