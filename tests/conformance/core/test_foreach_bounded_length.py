"""Conformance tests of the rule foreach-bounded-length (docs/spec/core.md)."""

from ._shared import accepted, compile_error, mtpc, rule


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
