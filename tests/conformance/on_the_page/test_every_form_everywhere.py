"""Each form of an expression, written in each place that takes an expression: the page holds the
same value everywhere, before and after a write (docs/spec/grammar.md, rule parser-expressions)."""

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule

DECLARED = """
(real k 2) (bool on true) (list[real] xs {k 5 7}) (point p [k 4]) (real|none w k)
(func[real] twice ((real x)) (* 2 x))
(func[real] own ((real x)) x)
(record st (real size k))
(scene s (circle c (x k) (r 3)) (circle d (r 1)))
"""
# The forms of an expression of type real, each equal to k.
REALS = {
    "a name": "k",
    "an if": "(if on k 0)",
    "an if of a group of conditions": "(if (and on (> k 0)) k (- (abs k)))",
    "a cond": "(cond ((not on) 0) (else k))",
    "a let": "(let ((z k)) z)",
    "an or?": "(or? w 0)",
    "an as": "(as real k)",
    "a call of an operator": "(+ k 0)",
    "a call of a built-in": "(min k 1000)",
    "a call of a function": "(own k)",
    "a call of an fn": "((fn ((real x)) x) k)",
    "a call of a chosen function": "((if on own twice) k)",
    "an attribute": "c.x",
    "a part": "p.x",
    "an item": "xs[0]",
    "a part of a record": "st.size",
    "a reduce": "(reduce {k} 0 +)",
    "a call with a named argument": "(max {k -2000} (key (fn ((real x)) x)))",
}
BOOLS = {
    "a name": "on",
    "a comparison": "(= on true)",
    "a not": "(not (not on))",
    "an and": "(and on true)",
    "an or": "(or on false)",
    "a membership": "(is (if on 1 none) real)",
    "a none?": "(none? (if on none 1))",
    "an if": "(if on true false)",
    "a let": "(let ((z on)) z)",
}
# Each place that takes an expression, as the declarations after which v holds its value.
PLACES = {
    "a variable": "(T v X)",
    "an argument of a function": "(func[T] f ((T q)) q) (T v (f X))",
    "an argument of an fn": "(T v ((fn ((T q)) q) X))",
    "a part of an if": "(T v (if (> k -5000) X X))",
    "a name of a let": "(T v (let ((q X)) q))",
    "the body of a let": "(T v (let ((q 1)) X))",
    "an item of a list": "(T v {X X}[1])",
    "an argument of a built-in on lists": "(T v (let ((q (joined {X} {X}))) q[1]))",
    "an argument of the function of a map": "(T v (let ((r (map {X} (fn ((T q)) q)))) r[0]))",
    "the default of an or?": "(T v (or? none X))",
    "an as": "(T v (as T X))",
    "a part of a record": "(record rr (T q X)) (T v rr.q)",
    "the body of a function": "(func[T] f () X) (T v (f))",
    "an argument of a motif": "(motif m ((T q)) (circle_)) | (T v s.i.q)",
}
BOOL_PLACES = {
    "an argument of a not": "(bool v (not (not X)))",
    "an argument of a comparison": "(bool v (= X true))",
    "an argument of a call with items": "(bool v (all {X X}))",
}
REAL_PLACES = {
    "a coordinate": "(point q [X 0]) (real v q.x)",
    "an argument of a built-in": "(real v (+ X 0))",
    "a part of a complex": "(real v (max X -5000))",
    "an attribute of a shape": "(real v e.x)",
    "a frame of a group": "(real v g.shift-x)",
}


def _source(place: str, type_: str, form: str) -> str:
    """What a place declares before the bar comes before the scene. A shape that it names is
    declared in the scene, where c is a name."""
    extra = ""
    if "e.x" in place:
        extra = "(circle e (x X) (r 1))"
    elif "g.shift-x" in place:
        extra = "(group g (shift-x X) (circle_))"
    elif "s.i.q" in place:
        extra = "(m i (q X))"
    before, _, text = place.rpartition("|")
    whole = before + DECLARED.replace("(circle d (r 1))", "(circle d (r 1)) " + extra) + text
    for written, meant in (
        ("(T ", f"({type_} "),
        ("[T]", f"[{type_}]"),
        ("(as T ", f"(as {type_} "),
    ):
        whole = whole.replace(written, meant)
    return whole.replace("X", form)


@rule("parser-expressions")
class TestEveryFormInEveryPlace:
    @pytest.mark.parametrize("place", {**PLACES, **REAL_PLACES}.items(), ids=lambda p: p[0])
    @pytest.mark.parametrize("form", REALS.items(), ids=lambda f: f[0])
    def test_a_real(self, form, place):
        page = live(_source(place[1], "real", form[1]))
        assert page["v"] == 2
        page["k"] = 9
        assert page["v"] == 9

    @pytest.mark.parametrize("place", {**PLACES, **BOOL_PLACES}.items(), ids=lambda p: p[0])
    @pytest.mark.parametrize("form", BOOLS.items(), ids=lambda f: f[0])
    def test_a_bool(self, form, place):
        page = live(_source(place[1], "bool", form[1]))
        assert page["v"] is True
        page["on"] = False
        assert page["v"] is False

    @pytest.mark.parametrize("form", REALS.items(), ids=lambda f: f[0])
    @pytest.mark.parametrize(
        "movement",
        [
            "(move v (to X) (duration 0))",
            "(jump v X)",
            "(move v (from X) (to X) (duration 1))",
            "(set-to X)",
            "(in-order (jump v (+ X 0)))",
        ],
    )
    def test_in_a_movement(self, form, movement):
        page = live(
            _source("| (real v 0) (animation set-to ((real to)) (jump v to))", "real", form[1])
            + f" (button b {movement.replace('X', form[1])})"
        )
        page["k"] = 9
        page.press("b")
        page.wait(1.2)
        assert page["v"] == 9


# A call of each built-in function, with the type of its value, and with X for one argument of type
# real, point, list, string, color, complex, bool or modular.
CALLS = [
    *(("real", f"({f} X)", "real", 0.5) for f in "abs exp sqrt log sin cos sind cosd".split()),
    *(("int", f"({f} X)", "real", 0.5) for f in "floor ceil round sign".split()),
    *(("real", f"({f} X 2)", "real", 3) for f in "+ - * / ^ mod min max".split()),
    *(("real", f"({f} 2 X)", "real", 3) for f in "+ - * / ^ mod min max".split()),
    *(("bool", f"({f} X 2)", "real", 3) for f in "< <= > >=".split()),
    ("real", "(max 1 X 2)", "real", 3),
    ("real", "(places X 2)", "real", 3),
    ("real", "(lerp X 2 0.5)", "real", 3),
    ("real", "(lerp 1 2 X)", "real", 0.5),
    ("real", "(dist X [0 0])", "point", [3, 4]),
    ("point", "(+ X [1 1])", "point", [3, 4]),
    ("point", "(* X 2)", "point", [3, 4]),
    ("point", "(/ X 2)", "point", [3, 4]),
    ("real", "X.x", "point", [3, 4]),
    ("real", "(sum X)", "list[real]", [3, 4]),
    ("list[real]", "(reversed X)", "list[real]", [3, 4]),
    ("list[real]", "(sorted X (fn ((real x)) x))", "list[real]", [4, 3]),
    ("list[real]", "(joined X {1})", "list[real]", [3, 4]),
    ("list[real]", "(repeated X 2)", "real", 3),
    ("list[real]", "(map X (fn ((real x)) x))", "list[real]", [3, 4]),
    ("list[real]", "(where X (fn ((real x)) true))", "list[real]", [3, 4]),
    ("int", "(count X (fn ((real x)) true))", "list[real]", [3, 4]),
    ("real", "(reduce X 0 +)", "list[real]", [3, 4]),
    ("bool", "(has? X 3)", "list[real]", [3, 4]),
    ("int", "X.length", "list[real]", [3, 4]),
    ("color", "(mix X #'blue' 0.5)", "color", "#ff0000ff"),
    ("bool", "(not X)", "bool", True),
    ("real", "(f X)", "real", 3),
    ("real", "((fn ((real x)) x) X)", "real", 3),
]


@rule("none-propagates")
@rule("may-evaluate-to-none")
class TestNoneInEachCall:
    """A call evaluates to none while an argument is none, and its type includes none."""

    @pytest.mark.parametrize(("type_", "call", "given", "value"), CALLS, ids=lambda x: str(x)[:40])
    def test_an_argument_that_may_be_none(self, type_, call, given, value):
        start = {"list[real]": "{}", "point": "[0 0]", "color": "#'red'", "bool": "false"}
        src = f"(func f ((real x)) x) ({given}|none w {start.get(given, 0)})"
        call = call.replace("X", "w")
        page = live(f"{src} ({type_}|none v {call})")
        page["w"] = None
        assert page["v"] is None
        page["w"] = value
        assert page["v"] is not None
        compile_error(f"{src} ({type_} v {call})")
