"""Conformance tests of the rule call-depth-proof (docs/spec/evaluation.md)."""

from hypothesis import given
from hypothesis import strategies as st

from ..support import examples
from ._shared import accepted, compile_error, pytest, rule

DOWN = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))\n"


@rule("call-depth-proof")
class TestCallDepthProof:
    @pytest.mark.parametrize(
        "form",
        [
            "(int n 3 (>= 0) (<= 255)) (int d (down n))",
            "(foreach i 2 (int @'v{i}' (down (+ 200 i))))",
            "(func[int] twice (((int (<= 100)) k)) (down (* 2 k)))"
            " (int n 3 (<= 100)) (int d (twice n))",
        ],
    )
    def test_a_call_that_stays_within_the_limit(self, form):
        accepted(DOWN + form)

    @pytest.mark.parametrize(
        "form",
        [
            "(int n 3) (int d (down n))",
            "(int n 3 (>= 0) (<= 256)) (int d (down n))",
            "(foreach i 2 (int @'v{i}' (down (+ 300 i))))",
            "(func[int] twice ((int k)) (down (* 2 k))) (int n 3 (<= 100)) (int d (twice n))",
        ],
    )
    def test_a_call_that_may_go_deeper_than_the_limit(self, form):
        compile_error(DOWN + form)

    @examples(20)
    @given(st.integers(250, 262))
    def test_the_greatest_depth_is_one_more_than_the_argument(self, n):
        src = DOWN + f"(int n 3 (>= 0) (<= {n})) (int d (down n))"
        (accepted if n + 1 <= 256 else compile_error)(src)


APPLY = "(func[int] ap ((func[int int] h) (int x)) (h x)) "


@rule("call-depth-proof")
class TestCallsOfFunctionValues:
    @pytest.mark.parametrize(
        "call, more",
        [
            ("(list[int] xs (map (range 0 n) down))", 1),
            ("(list[int] xs (map {n} (fn (x) (down x))))", 2),
            ("(int d (ap down n))", 2),
            ("(int d (let ((k (+ n 3))) (down k)))", 4),
        ],
    )
    def test_a_function_that_is_passed_is_called_there(self, call, more):
        src = DOWN + APPLY + "(int n 3 (>= 0) (<= {})) " + call
        accepted(src.replace("{}", str(256 - more)))
        compile_error(src.replace("{}", str(257 - more)))

    def test_a_call_in_a_function_that_is_passed_to_a_func(self):
        # The parameter y ranges over every int, whatever ap passes to it.
        compile_error(DOWN + APPLY + "(int n 3 (>= 0) (<= 9)) (int d (ap (fn (y) (down y)) n))")

    def test_a_function_that_is_passed_and_never_called(self):
        accepted(DOWN + APPLY.replace("(h x)", "x") + "(int n 3) (int d (ap down n))")

    def test_a_branch_that_never_runs(self):
        src = DOWN + "(func[int] f ((int m)) (if (> m 9) (down 9) (down m))) "
        accepted(src.replace("(> m 9)", "(> m 200)"))
        compile_error(src.replace("(down 9)", "(down m)"))

    def test_a_function_that_calls_itself_with_what_it_is_given(self):
        compile_error("(func[int] up ((int m)) (up m)) (int n 3 (>= 0) (<= 9)) (int d (up n))")

    def test_a_function_that_calls_itself_twice(self):
        fib = "(func[int] fib ((int m)) (if (< m 2) 1 (+ (fib (- m 1)) (fib (- m 2)))))"
        accepted(fib + " (int n 3 (>= 0) (<= 90)) (int d (fib n))")


@rule("call-depth-proof")
class TestAFunctionThatEvaluatesToAMovementAndCallsItself:
    K = "(real z 0) (int k 3 (>= 0) (<= {})) "
    F = "(func[movement] f ((int n)) (if (<= n 0) (move z (to 0)) {})) "
    ONE = F.format("(f (- n 1))")

    @pytest.mark.parametrize(
        "source",
        [
            ONE,
            ONE + "(button b (f k))",
            ONE + "(button b (f 3))",
            ONE + "(button b (in-order (wait 1) (f k)))",
            ONE + "(play p (in-order (f k) (f k)))",
            ONE + "(animation a (((int (>= 0) (<= 3)) i)) (f i)) (button b (a k))",
            F.format("(in-order (move z (to n)) (f (- n 1)))") + "(button b (f k))",
            F.format("(in-order (f (- n 1)) (f (- n 1)))") + "(button b (f k))",
            F.format("(let ((a (* 2 n))) (at-once (move z (to a)) (f (- n 1))))")
            + "(button b (f k))",
            "(func[movement|none] f ((int n)) (if (<= n 0) none"
            " (in-order (move z (to n) (duration 1)) (f (- n 1))))) (button b (in-order (f k)))",
        ],
    )
    def test_a_call_that_ends(self, source):
        accepted(self.K.format(3) + source)

    def test_the_greatest_depth(self):
        accepted(self.K.format(255) + self.ONE + "(button b (f k))")
        compile_error(self.K.format(256) + self.ONE + "(button b (f k))")

    def test_a_call_with_no_end_that_the_ranges_show(self):
        compile_error("(real z 0) (int k 3) " + self.ONE + "(button b (f k))")
        compile_error(self.K.format(3) + self.F.format("(f n)") + "(button b (f k))")
