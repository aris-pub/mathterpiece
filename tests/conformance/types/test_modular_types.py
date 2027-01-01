"""Conformance tests of the rule modular-types (docs/spec/types.md)."""

from hypothesis import example, given
from hypothesis import strategies as st

from ..support import examples, mtpc, obj
from ._shared import accepted, compile_error, rule

INTS = st.integers(-1000, 1000)


def wrapped(v: int, lo: int, hi: int) -> int:
    return lo + (v - lo) % (hi - lo)


@rule("modular-types")
class TestModularTypes:
    def test_a_modular_type_brings_a_value_in(self):
        m = accepted("((modular real 0 360) theta const@400)")
        assert m.get("theta").value.value == 40

    def test_a_modular_type_takes_no_comparison(self):
        accepted("((modular real 0 360) theta 10)")
        compile_error("((modular real 0 360) theta 10) (bool v (< theta 90))")

    @examples(50)
    @example(0, 1, 0, 0)
    @given(INTS, st.integers(1, 100), INTS, INTS)
    def test_a_received_number_and_a_sum_wrap(self, lo, width, v, n):
        hi = lo + width
        m = accepted(f"((modular int {lo} {hi}) h const@{v}) (int u (unwrap (+ h {n})))")
        assert m.get("h").value.value == wrapped(v, lo, hi)
        assert m.get("u").value.value == wrapped(wrapped(v, lo, hi) + n, lo, hi)

    def test_a_parameter_of_a_motif_brings_its_argument_in(self):
        src = (
            "(real a 400) (motif mark ((angle q 0)) (circle c (r 1) (rotate (unwrap q))))"
            " (motif mark2 ((angle q 400)) (circle c (r 1) (rotate (unwrap q))))"
            " (scene s (mark m1 (q 400)) (mark m2 (q a)) (mark m3 (q free@a)) (mark2 m4))"
        )
        d = mtpc(src)
        read = ["read", "real", 0, None]
        assert obj(d, "m1")["attrs"]["q"]["free"] == 40
        assert obj(d, "m2")["attrs"]["q"]["bound"][::2] == ["wrap", read]
        assert obj(d, "m3")["attrs"]["q"]["free-from"][::2] == ["wrap", read]
        assert obj(d, "m4")["attrs"]["q"]["free"] == 40
        assert obj(d, "m4.c")["attrs"]["rotate"]["free"] == 40

    def test_a_starting_value_known_only_while_drawing_is_brought_in(self):
        start = obj(mtpc("(real a 400) (angle v free@a)"), "v")["value"]["free-from"]
        assert start[::2] == ["wrap", ["read", "real", 0, None]]


@rule("modular-types")
class TestEndsThatReadAForeachName:
    EACH = "(foreach i 3 ((modular int 0 (+ i 5)) @'x-{i}' 6)) "

    def test_each_copy_has_ends_of_its_own(self):
        d = mtpc(self.EACH)
        assert [obj(d, f"x-{i}")["value"]["free"] for i in range(3)] == [1, 0, 6]

    def test_through_a_let(self):
        d = mtpc("(foreach i 2 (let ((n (+ i 5))) ((modular int 0 n) @'x-{i}' 6)))")
        assert [obj(d, f"x-{i}")["value"]["free"] for i in range(2)] == [1, 0]

    def test_one_copy_used_after_the_foreach(self):
        accepted(self.EACH + "(int a (unwrap x-2)) (button b (jump x-1 (+ x-1 1)))")

    def test_a_copy_with_the_lo_above_the_hi(self):
        compile_error("(foreach i 3 ((modular int 0 (- 2 i)) @'x-{i}' 6))")

    def test_an_end_that_no_copy_knows(self):
        compile_error("(real z 2) (foreach i 3 ((modular real 0 (+ z i)) @'x-{i}' 6))")
