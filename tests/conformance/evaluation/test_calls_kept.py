"""Conformance tests of the values of known calls (docs/spec/evaluation.md): the compiler keeps the
value of a call for the next call with the same arguments, and the page cannot tell."""

import json

import pytest

from mathterpiece.middle.compile import compile_source
from mathterpiece.middle.contract import write
from mathterpiece.middle.evaluate import Evaluator
from mathterpiece.middle.lower import _Lowerer
from mathterpiece.middle.prove import _Prover

from ..live import live
from ..support import accepted, compile_error

rule = pytest.mark.rule


@rule("same-value-at-both-times")
class TestCallsWithTheSameArguments:
    def test_a_function_that_calls_itself_twice(self):
        page = live(
            "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)) (down (- m 1)))))"
            " (int v (down 100))"
        )
        assert int(page["v"]) == 2**100 - 1

    def test_zero_with_each_sign(self):
        page = live("(func f ((real x)) (fmt x)) (string a (f 0.0)) (string b (f -0.0))")
        assert page.values("a", "b") == [
            live(f"(string a (fmt {x}))")["a"] for x in ("0.0", "-0.0")
        ]


@rule("call-depth-limit")
class TestTheDepthOfAKeptCall:
    F = "(func[int] f ((int m)) (if (<= m 0) 0 (+ 1 (f (- m 1))))) "
    # The calls in the body of a recursive function are checked only from outside.
    F += "(func[int] g ((int m)) (if (> m 1000) (g 0) (f m))) "

    def test_a_kept_call_counts_with_its_whole_depth(self):
        # f of 255 needs a depth of 256, and g needs one more.
        assert live(self.F + "(int a (f 255)) (int b (g 254))").values("a", "b") == [255, 254]
        compile_error(self.F + "(int a (f 255)) (int b (g 255))")

    def test_a_call_of_a_kept_call(self):
        compile_error(self.F + "(int a (f 200)) (int b (f 300))")


@pytest.fixture
def few_calls(monkeypatch):
    """Stops a compiler that evaluates the same call again and again."""
    calls = []
    run = Evaluator.applied

    def counted(*args):
        calls.append(1)
        assert len(calls) < 30_000, "the compiler evaluates the same calls again"
        return run(*args)

    monkeypatch.setattr(Evaluator, "applied", counted)


@rule("same-value-at-both-times")
@pytest.mark.usefixtures("few_calls")
class TestCallsThatAreNotKeptForLong:
    """A function that calls itself twice in each of 40 steps."""

    TWICE = "(func[T] f ((int m) (P p)) (if (<= m 0) END (+ (f (- m 1) p) (f (- m 1) p)))) "

    @pytest.mark.parametrize(
        ("p", "end", "given", "value"),
        [
            ("list[int]", "(sum p)", "{1 2}", 3),
            ("list[list[int]]", "(sum p[-1])", "{{1 2} {5}}", None),
            ("list[point]", "p.length", "{[1 2] [3 4]}", 2),
            ("int|none", "(or? p 7)", "none", 7),
            ("complex", "1", "1+2i", 1),
            ("func[int int]", "(p 4)", "(fn x (* 2 x))", 8),
            ("func[int int]", "(p 4)", "double", 8),
            ("record", "1", "r", 1),
        ],
    )
    def test_the_argument_is_no_number(self, p, end, given, value):
        end = f"(or? {end} 5)" if value is None else end
        src = "(record r (int a const@1)) (func double ((int x)) (* 2 x)) "
        src += self.TWICE.replace("T", "int").replace("P", p).replace("END", end)
        assert int(live(src + f"(int v (f 40 {given}))")["v"]) == (value or 5) * 2**40

    def test_an_equal_list_that_each_step_makes(self):
        src = "(func[int] f ((int m) (list[int] p)) (if (<= m 0) (sum p) (+ CALL CALL))) "
        src = src.replace("CALL", "(f (- m 1) {m 1})")
        assert int(live(src + "(int v (f 40 {}))")["v"]) == 2 * 2**40

    @pytest.mark.parametrize(
        "body",
        [
            "(let ((a (f (- m 1))) (b (f (- m 1)))) (+ a b))",
            "(let ((a (f (- m 1)))) (+ a (let ((b (f (- m 1)))) b)))",
            "(+ (f (- m 1)) (f (- m 1)))",
        ],
    )
    def test_a_call_that_is_not_known(self, body):
        src = f"(int z 1) (func[int] f ((int m)) (if (<= m 0) z {body})) (int v (f 40))"
        page = live(src)
        assert int(page["v"]) == 2**40
        page["z"] = 3
        assert int(page["v"]) == 3 * 2**40


@rule("same-value-at-both-times")
class TestArgumentsThatAFunctionCanTellApart:
    @pytest.mark.parametrize(
        ("p", "text", "a", "b"),
        [
            ("list[real]", "(fmt p[0])", "{0.0}", "{-0.0}"),
            ("list[real|bool]", "(fmt (= p[0] 1))", "{1}", "{true}"),
            ("complex", "(fmt p)", "1+0.0i", "1-0.0i"),
        ],
    )
    def test_two_arguments_in_one_evaluation(self, p, text, a, b):
        ends = f"(or? {text} '-')"
        src = (
            f"(func[string] f ((int m) ({p} p))"
            f" (if (<= m 0) {ends} (first-of (f (- m 1) p) (f (- m 1) p)))) "
        )
        src = "(func first-of ((string s) (string t)) (if (= s t) s 'x')) " + src
        both = f"(string v f'{{(f 9 {a})}} {{(f 9 {b})}}')"
        one = f"(string v f'{{(f 0 {a})}} {{(f 0 {b})}}')"
        assert live(src + both)["v"] == live(src + one)["v"]

    def test_two_functions_made_by_two_evaluations(self):
        src = (
            "(func[bool] f ((int m) (func[int int] g) (func[int int] h))"
            " (if (<= m 0) (= g h) (or (f (- m 1) g h) (f (- m 1) g h)))) "
            "(bool a (let ((k (fn ((int x)) x))) (f 10 k k)))"
            " (bool b (f 10 (fn ((int x)) x) (fn ((int x)) x)))"
        )
        assert live(src).values("a", "b") == [True, False]


@rule("call-depth-limit")
class TestTheDepthOfAKeptCallWithAList:
    F = "(func[int] f ((int m) (list[int] p)) (if (<= m 0) 0 (+ 1 (min CALL CALL)))) "
    F = F.replace("CALL", "(f (- m 1) p)")

    def test_the_whole_depth_counts(self):
        assert live(self.F + "(int v (f 255 {1}))")["v"] == 255
        compile_error(self.F + "(int v (f 256 {1}))")


@pytest.fixture
def few_proofs(monkeypatch):
    """Stops a compiler that proves, or looks through, the same body again and again."""
    steps = []
    for owner, name in (
        (_Prover, "_expr"),
        (_Prover, "reads_container"),
        (_Lowerer, "reads_const"),
    ):
        run = getattr(owner, name)

        def counted(*args, run=run, **named):
            steps.append(1)
            assert len(steps) < 100_000, "the compiler works through the same bodies again"
            return run(*args, **named)

        monkeypatch.setattr(owner, name, counted)


@rule("same-value-at-both-times")
@pytest.mark.usefixtures("few_calls", "few_proofs")
class TestAChainOfFunctions:
    """Each of 25 functions calls the one before it twice."""

    @pytest.mark.parametrize(
        ("p", "first", "given", "value"),
        [
            ("(int x)", "x", "3", 3),
            ("(int x)", "(+ x z)", "3", None),
            ("(list[int] x)", "(sum x)", "{1 2}", 3),
        ],
    )
    @pytest.mark.parametrize(
        "body",
        [
            "(+ (F x) (F x))",
            "(let ((a (F x)) (b (F x))) (+ a b))",
            "(if (= (F x) 0) 0 (* 2 (F x)))",
        ],
    )
    def test_its_value(self, p, first, given, value, body):
        chain = " ".join(f"(func f{k + 1} ({p}) {body.replace('F', f'f{k}')})" for k in range(25))
        src = f"(int z 1) (func f0 ({p}) {first}) {chain} (int v (f25 {given}))"
        doc = json.loads(write(compile_source(src)))
        (v,) = (o["value"] for o in doc["objects"] if o["name"] == "v")
        # With None the value is known only while drawing, and the page works it out.
        assert "bound" in v if value is None else int(v["free"]) == value * 2**25


@rule("range-rules", "form-types")
class TestTheRangeOfAKeptCall:
    def test_what_it_depends_on(self):
        # The range of a call depends on the ranges of its arguments, and on a name that a test of
        # an if around the call narrows.
        src = (
            "(real t 1 (>= 0) (<= 4)) (func a ((real x)) (* t x))"
            " (func b ((real x)) (+ (a x) (a 1)))"
            " (real u (if (<= t 1) (b 2) 3) (<= MOST)) (real w (b 2) (<= 12))"
        )
        accepted(src.replace("MOST", "3"))
        compile_error(src.replace("MOST", "2.9"))
        compile_error(src.replace("MOST", "3").replace("(<= 12)", "(<= 11)"))
