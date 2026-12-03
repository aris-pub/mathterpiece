"""Conformance tests of the rule foreach-bounded-length (docs/spec/core.md)."""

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
