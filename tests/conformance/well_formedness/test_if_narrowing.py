"""Conformance tests of the rule if-narrowing (docs/spec/well-formedness.md)."""

from ..live import live
from ._shared import (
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
    @examples(60)
    @given(SMALL, WIDTH, st.integers(-8, 8), st.sampled_from(OPS), st.sampled_from("AB"))
    def test_the_range_of_an_int_in_each_branch(self, lo, w, c, op, branch):
        hi = lo + w
        part = int_part(lo, hi, op if branch == "A" else FAILS[op], c)
        assume(part != (lo, hi))
        narrowed("int", lo, hi, f"({op} n {c})", branch, part)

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

    def test_a_quotient_in_the_branch_where_the_divisor_is_not_0(self):
        accepted("(func[real] f (((int (>= 0) (<= 5)) k)) (if (= k 0) 0 (/ 1 k)))")


@rule("if-narrowing")
class TestRealNarrowing:
    @examples(60)
    @given(SMALL, WIDTH, st.integers(-12, 12), st.sampled_from(OPS), st.sampled_from("AB"))
    def test_the_range_of_a_real_in_each_branch(self, lo, w, c2, op, branch):
        lo, hi, c = float(lo), float(lo + w), c2 / 2
        assume(op not in ("=", "!=") or lo <= c <= hi)
        part = real_part(lo, hi, op if branch == "A" else FAILS[op], c)
        assume(part != (lo, hi))
        narrowed("real", lo, hi, f"({op} n {c!r})", branch, part)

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

    def test_a_real_above_0_starts_at_the_next_binary64_number(self):
        range_is(function("real", -1.0, 1.0, "(> n 0)", "A"), 5e-324, 1.0)


@rule("if-narrowing")
class TestRatioNarrowing:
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
            "(> (+ k 0) 0)",
            "(> k j)",
            "(> (* 2 k) 0)",
            "(or (> k 0) (> j 0))",
            "(not (and (= k 0) (= j 0)))",
        ],
    )
    def test_a_condition_that_is_not_a_comparison_of_a_name_with_a_known_number(self, cond):
        compile_error(self.G + f"(func f ({self.K} ((int (>= 0) (<= 5)) j)) (if {cond} (g k) 1))")


CONDITIONS = st.recursive(
    st.tuples(st.sampled_from(OPS), st.integers(-2, 7)),
    lambda c: st.one_of(
        st.tuples(st.just("not"), c),
        st.tuples(st.sampled_from(["and", "or"]), c, c),
        st.tuples(st.sampled_from(["and", "or"]), c, c, c),
    ),
    max_leaves=4,
)


def written(c) -> str:
    if c[0] in HOLDS:
        return f"({c[0]} n {c[1]})"
    return f"({c[0]} {' '.join(map(written, c[1:]))})"


def met(c, n: int) -> bool:
    if c[0] in HOLDS:
        return HOLDS[c[0]](n, c[1])
    if c[0] == "not":
        return not met(c[1], n)
    return (all if c[0] == "and" else any)(met(x, n) for x in c[1:])


def part_left(c, holds: bool, ns: list) -> list:
    """The ints from the smallest to the largest that the rule leaves of ns, worked out from its
    text: one comparison after another, and nothing where either of two conditions may decide."""
    if c[0] in HOLDS:
        kept = [n for n in ns if HOLDS[c[0]](n, c[1]) == holds]
        return list(range(min(kept), max(kept) + 1)) if kept else []
    if c[0] == "not":
        return part_left(c[1], not holds, ns)
    if holds == (c[0] == "and"):
        for x in c[1:]:
            ns = part_left(x, holds, ns)
        return ns
    return ns


@rule("if-narrowing")
class TestAndOrAndNot:
    @given(c=CONDITIONS, lo=st.integers(-1, 3), size=st.integers(0, 4))
    def test_the_range_in_each_branch(self, c, lo, size):
        ns = list(range(lo, lo + size + 1))
        for holds in (True, False):
            left = part_left(c, holds, ns)
            # Every value for which the branch runs is in the range that the rule gives.
            assert set(n for n in ns if met(c, n) == holds) <= set(left)
            if not left:
                continue
            source = function("int", lo, lo + size, written(c), "A" if holds else "B")
            range_is(source, min(left), max(left), "int")

    @pytest.mark.parametrize(
        ("source", "k", "v"),
        [
            ("(real v (if (and (> k 0) (< k 1)) (/ 1 k) 0))", 0.5, 2),
            ("(real v (if (and (< k 1) (> k 0)) (/ 1 k) 0))", 0, 0),
            ("(real v (if (and (< k 1) (> k 0) (!= k 0.5)) (/ 1 k) 0))", 0.25, 4),
            ("(real v (if (or (<= k 0) (> k 1)) 0 (/ 1 k)))", 0.5, 2),
            ("(real v (if (not (<= k 0)) (/ 1 k) 0))", 0.5, 2),
            ("(real v (if (not (or (<= k 0) (> k 1))) (/ 1 k) 0))", 0.5, 2),
            ("(real v (cond ((and (> k 0) (< k 1)) (/ 1 k)) (else 0)))", 0.5, 2),
            ("(real|none n 4) (real v (if (and (is n real) (> k 0)) (+ n (/ 1 k)) 0))", 0.5, 6),
        ],
    )
    def test_a_division_that_never_gives_none(self, source, k, v):
        page = live(f"(real k 1) {source}")
        page["k"] = k
        assert page["v"] == v

    def test_each_name_of_the_conditions_is_part_left(self):
        page = live(
            "(real a 1) (real b 1) (real v (if (and (> a 0) (< b 0)) (+ (/ 1 a) (/ 1 b)) 0))"
        )
        assert page["v"] == 0
        page["b"] = -0.5
        assert page["v"] == -1

    def test_the_other_branch_is_not_part_left(self):
        compile_error("(real k 1) (real v (if (and (> k 0) (< k 1)) 0 (/ 1 k)))")
        compile_error("(real k 1) (real v (if (or (> k 0) (< k -1)) (/ 1 k) 0))")


@rule("if-narrowing")
class TestATestForNone:
    @pytest.mark.parametrize(
        "source",
        [
            "(if (some? v) (* v 2) 0)",
            "(if (none? v) 0 (* v 2))",
            "(if (!= v none) (* v 2) 0)",
            "(if (!= none v) (* v 2) 0)",
            "(if (= v none) 0 (* v 2))",
            "(if (not (none? v)) (* v 2) 0)",
            "(cond ((none? v) 0) (else (* v 2)))",
            "(if (and (some? v) (< v 9)) (* v 2) 0)",
            "(if (or (none? v) (> v 9)) 0 (* v 2))",
            "(let ((w v)) (if (some? w) (* w 2) 0))",
        ],
    )
    @pytest.mark.parametrize("value", ["2", "const@2"])
    def test_the_other_branch_holds_a_value(self, source, value):
        page = live(f"(real|none v {value}) (real w {source})")
        assert page["w"] == 4
        if value == "2":
            page["v"] = None
            assert page["w"] == 0
            page["v"] = 3
            assert page["w"] == 6

    def test_a_parameter_of_a_function(self):
        page = live(
            "(real|none k 3) (func twice ((real|none x)) (if (some? x) (* 2 x) -1))"
            " (real w (twice k))"
        )
        assert page["w"] == 6
        page["k"] = None
        assert page["w"] == -1

    def test_the_range_of_the_value_stays(self):
        range_is("(func f (((real|none (>= 1) (<= 4)) n)) (if (some? n) (probe n) none))", 1, 4)

    @pytest.mark.parametrize(
        "source",
        [
            "(if (none? v) (* v 2) 0)",
            "(if (some? v) 0 (* v 2))",
            "(if (some? k) (* v 2) 0)",
            "(if (or (some? v) (some? k)) (* v 2) 0)",
        ],
    )
    def test_a_branch_where_it_may_be_none(self, source):
        compile_error(f"(real|none k 1) (real|none v 2) (real w {source})")
