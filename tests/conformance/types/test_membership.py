"""Conformance tests of the rule membership (docs/spec/types.md)."""

from ..support import mtpc, obj, value
from ._shared import accepted, compile_error, pytest, rule


@rule("membership")
class TestMembership:
    def test_is_narrows_a_union(self):
        accepted("(func size ((point|circle p)) (if (is p circle) p.r 0))")


KNOWN = [
    ("(is 3 (int (<= 2)))", False),
    ("(is 2 (int (<= 2)))", True),
    ("(is 2 (int (< 2)))", False),
    ("(is 2.5 (real (> 2.5)))", False),
    ("(is 1/3 (ratio (<= 1/3)))", True),
    ("(is 1/3 (real (<= 1/3)))", True),
    ("(is 1/2 (ratio (one-of 1/2 1/3)))", True),
    ("(is 1/4 (ratio (one-of 1/2 1/3)))", False),
    ("(is 'a' (string (one-of 'a' 'b')))", True),
    ("(is 'c' (string (one-of 'a' 'b')))", False),
    ("(is 'ab' (string (length 2)))", True),
    ("(is 'abc' (string (length 2)))", False),
    ("(is true (bool (one-of true)))", True),
    ("(is false (bool (one-of true)))", False),
    ("(is [0 0] (point (one-of [0 0])))", True),
    ("(is [0 1] (point (one-of [0 0])))", False),
    ("(is #'red' (color (one-of #'red')))", True),
    ("(is {1 2} (list[int] (length 2)))", True),
    ("(is {1 2} (list[int] (length 3)))", False),
    ("(is {1 2} list[(int (>= 1))])", True),
    ("(is {0 2} list[(int (>= 1))])", False),
    ("(is {0 2} (list[int] (one-of {0 2} {1})))", True),
    ("(is 3 small|string)", False),
    ("(is 'a' small|string)", True),
    ("(is 3 pos2)", True),
    ("(is -3 pos2)", False),
    # These are known by the range or the choices of X.
    ("(is k (real (>= 0)))", True),
    ("(is k (real (>= -1)))", True),
    ("(is k (real (> 5)))", False),
    ("(is k (real (< 0)))", False),
    ("(is k (real (one-of -1 7)))", False),
    ("(is side (string (one-of 'a' 'b' 'c')))", True),
    ("(is side (string (one-of 'c')))", False),
    ("(is side (string (length 1)))", True),
    ("(is xs (list[real] (length 2)))", True),
    ("(is xs (list[real] (length 3)))", False),
    ("(is c (real (>= 3)))", True),
    ("(is c (real (> 3)))", False),
    ("(is r below|none)", False),
]
DECLARED = (
    "(type pos2 real (>= 0)) (type small int (<= 2)) (type below real (< 0))"
    " (real k 1 (>= 0) (<= 5)) (string side 'a' (one-of 'a' 'b'))"
    " (list[real] xs {1 2} (length 2)) (real c const@3) (real r 1 (>= 0)) (real u 1)"
    " (string word 'a') (bool on true) (point p [0 0]) (list[real] ys {1 2}) (real|none q 1) "
)


def written_type(src: str):
    """The type T of the (is X T) that the variable v holds."""
    bound = obj(mtpc(DECLARED + src), "v")["value"]["bound"]
    assert bound[0] == "is"
    return bound[3]


@rule("membership")
class TestConditions:
    @pytest.mark.parametrize("test, expected", KNOWN)
    def test_known_when_compiling(self, test, expected):
        assert value(DECLARED + f"(bool v {test})", "v") is expected

    @pytest.mark.parametrize(
        "test, base, conditions",
        [
            ("(is u (real (>= 0)))", "real", [[">=", 0]]),
            ("(is k (real (<= 2)))", "real", [["<=", 2]]),
            ("(is u (int (<= 2)))", "int", [["<=", 2]]),
            ("(is word (string (one-of 'a')))", "string", [["one-of", ["a"]]]),
            ("(is word (string (length 2)))", "string", [["length", 2]]),
            ("(is on (bool (one-of true)))", "bool", [["one-of", [True]]]),
            ("(is p (point (one-of [0 0])))", "point", [["one-of", [[0, 0]]]]),
            ("(is ys (list[real] (length 2)))", {"list": "real"}, [["length", 2]]),
            ("(is q (real|none (>= 0)))", "real", [[">=", 0]]),
        ],
    )
    def test_worked_out_while_drawing(self, test, base, conditions):
        t = written_type(f"(bool v {test})")
        t = t["union"][0] if "union" in t else t
        assert t == {"where": base, "conditions": conditions}

    def test_the_conditions_of_the_items_of_a_list(self):
        t = written_type("(bool v (is ys list[(real (>= 0))]))")
        assert t == {"list": {"where": "real", "conditions": [[">=", 0]]}}

    def test_a_type_with_no_conditions(self):
        assert written_type("(bool v (is u int))") == "int"


VALUES = [
    ("(is 2.0 int)", True),
    ("(is 2.5 int)", False),
    ("(is (* 2 1.5) int)", True),
    ("(is b int)", True),
    ("(is h int)", False),
    ("(is b (int (<= 1)))", False),
    ("(is 2.5 ratio)", True),
    ("(is 4/2 int)", True),
    ("(is 1/2 int)", False),
    ("(is {1.0 2.0} list[int])", True),
    ("(is {1.0 2.5} list[int])", False),
    ("(is n real)", False),
    ("(is n none)", True),
    ("(is m real)", True),
    ("(is m none)", False),
    ("(is t string)", True),
    ("(is t real)", False),
    ("(g 3)", True),
    ("(gr 3)", True),
    ("(gr 2.5)", False),
    # A string may have the text of a color.
    ("(is hex string)", True),
    ("(is hex color)", False),
    ("(is red string)", False),
    ("(is red color)", True),
    ("(is red (string|color (one-of '#ff0000ff')))", False),
    ("(is (as list[string|color] {hex}) list[color])", False),
    ("(is (as list[string|color] {hex}) list[string])", True),
]
CONSTS = (
    "(real b const@2) (real h const@2.5) (real|none n const@none) (real|none m const@1)"
    " (string|color hex const@'#ff0000ff') (string|color red const@#'red')"
    " (real|string t const@'a') (func g ((int x)) (is x int)) (func gr ((real x)) (is x int)) "
)


@rule("membership")
class TestAKnownValue:
    @pytest.mark.parametrize("test, expected", VALUES)
    def test_it_is_worked_out_when_compiling(self, test, expected):
        assert value(CONSTS + f"(bool v {test})", "v") is expected

    def test_in_each_copy_of_a_foreach(self):
        d = mtpc("(foreach k {1.0 1.5} (bool @'v-{(round (* 2 k))}' (is k int)))")
        values = [v for o in d["objects"] for k, v in o["value"].items() if k != "type"]
        assert values == [True, False]

    def test_a_count_may_use_it(self):
        accepted("(foreach i (if (is 2.0 int) 2 1) (real @'v-{i}' i)) (real w v-1)")

    def test_a_value_known_only_while_drawing_is_tested_while_drawing(self):
        assert written_type("(real z 2) (bool v (is z int))") == "int"


NARROW = "(func need (((real (>= 2)) x)) x) (func only-a (((string (one-of 'a')) s)) s) " + DECLARED


@rule("membership")
class TestNarrowingByConditions:
    @pytest.mark.parametrize(
        "src",
        [
            "(real v (if (is u (real (>= 2))) (need u) 0))",
            "(real v (if (is u (real (< 2))) 0 (need u)))",
            "(real v (if (is k (real (>= 0) (< 2))) 0 (need k)))",
            "(real v (if (is q (real (>= 2))) (need q) 0))",
            "(string v (if (is word (string (one-of 'a'))) (only-a word) ''))",
            "(string v (if (is side (string (one-of 'b'))) '' (only-a side)))",
            "(real v (if (is ys (list[real] (length 2))) ys[1] 0))",
            "(func f ((real|string x)) (if (is x (real (>= 2))) (need x) 0))",
        ],
    )
    def test_the_branch_where_the_conditions_hold(self, src):
        accepted(NARROW + src)

    @pytest.mark.parametrize(
        "src",
        [
            "(real v (if (is u (real (>= 1))) (need u) 0))",
            "(real v (if (is u (real (>= 2))) 0 (need u)))",
            "(real v (if (is u (real (<= 2))) 0 (need (- u 1))))",
            "(real v (if (is q (real (>= 2))) 0 (need q)))",
            "(string v (if (is word (string (one-of 'a' 'b'))) (only-a word) ''))",
            "(string v (if (is word (string (one-of 'a'))) '' (only-a word)))",
            # X may still be a real in the second branch, one below 2.
            "(func f ((real|string x)) (if (is x (real (>= 2))) '' (concat 'a' x)))",
        ],
    )
    def test_a_branch_where_they_may_not_hold(self, src):
        compile_error(NARROW + src)

    def test_a_branch_that_never_runs_is_not_checked(self):
        accepted(NARROW + "(real v (if (is k (real (<= 9))) 1 (need 'a')))")
