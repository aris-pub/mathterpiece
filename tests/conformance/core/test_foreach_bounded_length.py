"""Conformance tests of the rule foreach-bounded-length (docs/spec/core.md)."""

from mtpc_check import errors

from ..support import raw_mtpc
from ._shared import accepted, compile_error, mtpc, obj, pytest, rule


@rule("foreach-bounded-length")
class TestForeachBoundedLength:
    def test_a_count_known_only_while_drawing_makes_its_upper_bound_of_copies(self):
        d = mtpc("(int n 3 (>= 0) (<= 5)) (scene s (foreach k n (circle @'c-{k}' (r 1))))")
        assert {f"c-{k}" for k in range(5)} <= set(d["names"])
        assert "c-5" not in d["names"]

    def test_a_range_known_only_while_drawing(self):
        d = mtpc(
            "(int n 3 (>= 0) (<= 5)) "
            "(scene s (foreach k (range 0 n (gap 1)) (circle @'c-{k}' (r 1))))"
        )
        assert {f"c-{k}" for k in range(5)} <= set(d["names"])

    def test_with_no_upper_bound_it_is_an_error(self):
        compile_error("(int n 3 (>= 0)) (scene s (foreach k n (circle @'c-{k}' (r 1))))")

    def test_a_count_that_is_a_parameter_of_a_motif(self):
        # The body is checked once, for every value of the parameter (Rule check-bodies-once).
        gauge = "(motif gauge ((int ticks 10)) (foreach i ticks (circle_ (r 1)))) "
        compile_error(gauge)
        compile_error(gauge + "(scene s (gauge g))")
        const = "(motif gauge ((int ticks const@10)) (foreach i ticks (circle_ (r 1)))) "
        accepted(const + "(scene s (gauge g) (gauge h (ticks 3)))")
        compile_error(const + "(int n 4) (scene s (gauge g (ticks n)))")
        bounded = "(motif gauge (((int (<= 20)) ticks 10)) (foreach i ticks (circle_ (r 1)))) "
        d = mtpc(bounded + "(scene s (gauge g)) (slider sl g.ticks (from 0) (to 20))")
        assert sum(o["kind"] == "circle" for o in d["objects"]) == 20

    def test_a_list_with_no_upper_bound_of_its_length_is_an_error(self):
        compile_error("(list[real] xs free@{1 2}) (scene s (foreach x xs (circle_ (r 1))))")
        compile_error("(bool b true) (scene s (foreach x (if b {1 2} {3}) (circle_ (r 1))))")
        accepted("(list[real] xs free@{1 2} (length 2)) (scene s (foreach x xs (circle_ (r 1))))")


N = "(int n 3 (>= {lo}) (<= 5)) "
COPIES = N + "(scene s (group g (foreach k {over} (circle @'c-{{k}}' (r 1))))) "


@rule("foreach-bounded-length")
class TestReadsOfACopyThatMayBeNone:
    @pytest.mark.parametrize("over", ["n", "(range 0 n)", "(range 0 (+ n 0) (gap 1))"])
    def test_a_read_from_outside_the_foreach_may_be_none(self, over):
        src = COPIES.format(lo=0, over=over)
        for read in ("c-4.r", "c-0.r", "(. (name 'c-2') 'r')", "g[1].r", "(. (. g 'c-1') 'r')"):
            compile_error(src + f"(real v {read})")
            accepted(src + f"(real|none v {read}) (real w (or? {read} 0))")

    def test_a_copy_below_the_lower_end_of_the_count_is_never_none(self):
        src = COPIES.format(lo=2, over="n")
        accepted(src + "(real v c-0.r) (real w c-1.r) (real u g[1].r)")
        compile_error(src + "(real v c-2.r)")
        compile_error(src + "(real v g[2].r)")

    def test_the_lower_bound_of_the_length_of_a_range(self):
        src = COPIES.format(lo=1, over="(range 0 (* 2 n) (gap 2))")
        accepted(src + "(real v c-0.r)")
        compile_error(src + "(real v c-2.r)")
        src = COPIES.format(lo=2, over="(range 0 1 (num n))").replace("@'c-{k}'", "none")
        accepted(src + "(real v g[1].r)")
        compile_error(src + "(real v g[2].r)")

    def test_a_copy_of_a_foreach_over_a_known_list_is_never_none(self):
        accepted(COPIES.format(lo=0, over="3") + "(real v c-2.r)")
        accepted(
            "(list[real] xs free@{1 2} (length 2)) "
            + COPIES.format(lo=0, over="xs").replace("@'c-{k}'", "none")
            + "(real v g[1].r)"
        )

    def test_a_read_in_a_copy_of_a_copy_before_it_is_never_none(self):
        src = N.format(lo=0) + "(scene s (foreach k n (circle @'c-{k}' (r (if (= k 0) 1 READ)))))"
        accepted(src.replace("READ", "@'c-{(- k 1)}'.r"))
        accepted(src.replace("READ", "c-0.r"))

    def test_a_read_in_a_copy_of_a_shape_of_its_own(self):
        accepted(
            N.format(lo=0)
            + "(scene s (foreach k n (circle @'c-{k}' (r 1)) (circle @'d-{k}' (r @'c-{k}'.r))))"
        )

    def test_a_read_in_a_copy_of_another_foreach_may_be_none(self):
        src = COPIES.format(lo=0, over="n").replace("(scene s", "(scene s (group_ (circle_ (r 1)))")
        src = src.rstrip()[:-1] + " (foreach k n (circle @'d-{k}' (r READ)))) "
        compile_error(src.replace("READ", "@'c-{k}'.r"))
        accepted(src.replace("READ", "(or? @'c-{k}'.r 1)"))

    def test_a_foreach_in_a_foreach(self):
        src = (
            "(int n 3 (>= 1) (<= 5)) (int m 1 (>= 0) (<= 2)) (scene s (foreach i n (foreach j m"
            " (circle @'c-{i}-{j}' (r 1)) (circle @'d-{i}-{j}' (r READ)))))"
        )
        accepted(src.replace("READ", "@'c-{i}-{j}'.r"))
        accepted(src.replace("READ", "(if (= i 0) 1 @'c-{(- i 1)}-{j}'.r)"))
        compile_error(src.replace("READ", "1") + " (real v c-0-0.r)")
        inner = src.replace("(foreach j m", "(foreach j (min m (* 2 i))")
        compile_error(inner.replace("READ", "(if (= i 0) 1 @'c-{(- i 1)}-{j}'.r)"))

    def test_the_type_of_the_read_in_the_mtpc(self):
        src = (
            COPIES.format(lo=1, over="n")
            + "(real|none v c-4.r) (real w c-0.r) (real u (+ 1 (or? c-4.r 0)))"
        )
        d = mtpc(src)
        ids = {k: d["names"][f"c-{k}"] for k in (0, 4)}
        none = {"union": ["real", "none"]}
        assert obj(d, "v")["value"]["bound"] == ["read", none, ids[4], "r", None]
        assert obj(d, "w")["value"]["bound"] == ["read", "real", ids[0], "r", None]
        assert str(["read", none, ids[4], "r", None]) in str(obj(d, "u")["value"]["bound"])

    def test_the_copies_in_the_body_of_a_motif(self):
        src = N.format(lo=1) + "(motif m () (foreach k n (circle @'c-{k}' (r 1)))) (scene s (m a)) "
        accepted(src + "(real v a.c-0.r) (real|none w a.c-4.r)")
        compile_error(src + "(real v a.c-4.r)")

    def test_a_listener_on_a_copy_that_may_be_none(self):
        src = COPIES.format(lo=0, over="n")
        accepted(src + "(canvas v s (on-click c-4 (move c-4.r (to 2))) (on-drag c-3 c-3.pos))")


VARIABLES = "(int n 3 (>= {lo}) (<= 5)) (foreach k {over} (real @'v-{{k}}' {value})) "


@rule("foreach-bounded-length")
class TestAVariableOfACopyThatMayBeNone:
    @pytest.mark.parametrize("over", ["n", "(range 0 n)", "(range 0 (+ n 0) (gap 1))"])
    @pytest.mark.parametrize("value", ["0", "k", "const@k", "(* 2 k)", "(* k n)"])
    def test_a_read_from_outside_the_foreach_may_be_none(self, over, value):
        src = VARIABLES.format(lo=0, over=over, value=value)
        for read in ("v-4", "v-0", "(name 'v-2')"):
            compile_error(src + f"(real w {read})")
            accepted(src + f"(real|none w {read}) (real u (or? {read} 0))")

    def test_a_copy_below_the_lower_end_of_the_count_is_never_none(self):
        src = VARIABLES.format(lo=2, over="n", value="k")
        accepted(src + "(real w v-0) (real u v-1)")
        compile_error(src + "(real w v-2)")

    def test_a_copy_of_a_foreach_over_a_known_list_is_never_none(self):
        accepted(VARIABLES.format(lo=0, over="3", value="k") + "(real w v-2)")

    def test_a_read_in_its_own_copy_or_of_a_copy_before_it_is_never_none(self):
        accepted(
            "(int n 3 (>= 0) (<= 5)) (foreach k n (real @'v-{k}' k) (real @'w-{k}' @'v-{k}')"
            " (real @'u-{k}' (if (= k 0) 1 @'v-{(- k 1)}')))"
        )

    @pytest.mark.parametrize("value", ["k", "const@k", "(* k n)"])
    def test_the_read_in_the_mtpc_tests_whether_the_copy_is_there(self, value):
        d = mtpc(VARIABLES.format(lo=1, over="n", value=value) + "(real|none w v-4) (real u v-0)")
        bound = obj(d, "w")["value"]["bound"]
        n = d["names"]["n"]
        assert bound[0] == "if"
        assert bound[2] == [
            "builtin",
            "bool",
            "<",
            ["lit", "int", 4],
            ["read", "int", n, None, None],
        ]
        assert bound[4] == ["lit", {"union": ["real", "none"]}, None]
        assert [n, None] in obj(d, "w")["value"]["deps"]

    def test_the_mtpc_tells_whether_the_copy_of_a_variable_or_a_shape_exists(self):
        # The page writes nothing to a copy that does not exist, so that the copy holds what it
        # had when it comes back (docs/mtpc.md, "Objects").
        d = mtpc(
            "(int n 3 (>= 0) (<= 5)) (foreach k n (real @'v-{k}' 0))"
            " (scene s (foreach k n (circle @'c-{k}' (r 1))))"
        )
        n = d["names"]["n"]
        for name in ("v-4", "c-4"):
            assert obj(d, name)["copy-exists"] == {
                "bound": [
                    "builtin",
                    "bool",
                    "<",
                    ["lit", "int", 4],
                    ["read", "int", n, None, None],
                ],
                "deps": [[n, None]],
                "type": "bool",
            }
        assert "copy-exists" not in obj(mtpc("(foreach k 3 (real @'v-{k}' 0))"), "v-2")
        shape = obj(mtpc("(bool on true) (scene s (circle|none c (r 1)) (exists-when c on))"), "c")
        assert "copy-exists" not in shape

    def test_a_foreach_in_a_foreach(self):
        src = (
            "(int n 3 (>= 1) (<= 5)) (int m 1 (>= 0) (<= 2))"
            " (foreach i n (foreach j m (real @'v-{i}-{j}' (+ i j))))"
        )
        compile_error(src + " (real w v-0-0)")
        d = mtpc(src + " (real|none w v-2-1)")
        deps = obj(d, "w")["value"]["deps"]
        assert [d["names"]["n"], None] in deps and [d["names"]["m"], None] in deps

    def test_the_length_of_a_list_in_a_copy_may_be_none(self):
        src = "(int n 3 (>= 0) (<= 5)) (foreach k n (list[real] @'v-{k}' {1 2})) "
        compile_error(src + "(int w v-4.length)")
        accepted(src + "(int|none w v-4.length) (real|none u v-4[0])")

    def test_the_variables_of_a_motif(self):
        src = (
            "(int n 3 (>= 1) (<= 5)) (motif m () (foreach k n (real @'v-{k}' k))"
            " (circle c (r 1))) (scene s (m a)) "
        )
        accepted(src + "(real w a.v-0) (real|none u a.v-4)")
        compile_error(src + "(real u a.v-4)")


@rule("foreach-bounded-length")
class TestNoBoundBelowTheNumberLimit:
    @pytest.mark.parametrize(
        "over", ["(floor c.r)", "(range 0 (floor c.r))", "(floor (dist [0 0] c.pos))"]
    )
    def test_a_range_that_ends_at_the_number_limit_is_an_error(self, over):
        compile_error(
            f"(scene s (circle c (r 3)) (foreach i {over} (rect_ (x i) (width 1) (height 1))))"
        )


def _below(k: int, count: list, n: int) -> dict:
    """The copy-exists of copy k of a foreach over the count n."""
    return {
        "bound": ["builtin", "bool", "<", ["lit", "int", k], count],
        "deps": [[n, None]],
        "type": "bool",
    }


@rule("foreach-bounded-length")
class TestOptionsAndGuardsOfACopy:
    # A copy of an option or of a guard is none while k is not below the count, so it is then no
    # option and no guard.
    N = "(int n 2 (>= 0) (<= 4)) "

    def test_the_options_of_a_foreach_over_a_count_known_only_while_drawing(self):
        d = mtpc(self.N + "(int m 0) (select f m (opt 9) (foreach i n (opt i)))")
        options = obj(d, "f")["options"]
        assert [o["value"]["free"] for o in options] == [9, 0, 1, 2, 3]
        assert "copy-exists" not in options[0]
        n = d["names"]["n"]
        count = ["read", "int", n, None, None]
        assert [o["copy-exists"] for o in options[1:]] == [_below(k, count, n) for k in range(4)]

    def test_the_options_of_a_foreach_over_a_list_known_only_while_drawing(self):
        src = "(int m 0) (select f m (foreach v (range 1 n) (opt (* 2 v))))"
        options = obj(mtpc(self.N + src), "f")["options"]
        assert [o["value"]["free"] for o in options] == [2, 4, 6]
        assert all("bound" in o["copy-exists"] for o in options)

    def test_the_guards_of_a_foreach_over_a_count_known_only_while_drawing(self):
        src = "(real m 0) (slider f m (from 0) (to 1) (foreach i n (> m (* i 1/4))))"
        d = mtpc(self.N + src)
        guards = obj(d, "f")["conditions"]
        assert [g["limit"]["free"] for g in guards] == [0, 0.25, 0.5, 0.75]
        n = d["names"]["n"]
        count = ["read", "int", n, None, None]
        assert [g["copy-exists"] for g in guards] == [_below(k, count, n) for k in range(4)]

    def test_a_foreach_over_a_count_known_when_compiling_has_no_copy_exists(self):
        d = mtpc("(int m 0) (select f m (foreach i 2 (opt i)) (foreach i 2 (>= m i)))")
        assert all("copy-exists" not in x for x in obj(d, "f")["options"])
        assert all("copy-exists" not in x for x in obj(d, "f")["conditions"])

    def test_the_mtpc_matches_the_schema(self):
        src = "(int m 0) (select f m (foreach i n (opt i) (>= m i)))"
        assert errors(raw_mtpc(self.N + src)) == []

    def test_a_foreach_of_options_with_no_upper_bound_is_an_error(self):
        compile_error("(int n 2 (>= 0)) (int m 0) (select f m (foreach i n (opt i)))")
