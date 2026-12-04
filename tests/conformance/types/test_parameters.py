"""Conformance tests of the rule parameters (docs/spec/types.md)."""

from ..support import free, mtpc, obj, value
from ._shared import accepted, compile_error, pytest, rule


@rule("parameters")
class TestParameters:
    @pytest.mark.parametrize(
        "src",
        [
            "(func f ((real x 'a')) x)",
            "(real a 1) (func f ((real x a)) x)",
            "(func f (((real (>= 0)) x)) x) (real v (f -1))",
            "(func g ((func[real real real] h)) (h 2))",
        ],
    )
    def test_errors(self, src):
        compile_error(src)

    def test_a_parameter_left_out_holds_its_default(self):
        src = "(func f ((real x) (real y 5)) (+ x y)) (real v (f 1))"
        assert accepted(src).get("v").value.value == 6

    def test_a_parameter_with_no_default_holds_the_default_value_of_its_type(self):
        assert accepted("(func f ((real x) (real y)) y) (real v (f 1))").get("v").value.value == 0

    def test_a_bare_parameter_of_fn_takes_the_expected_type(self):
        assert accepted("(list[real] v (map {1 2} (fn x (* 2 x))))").get("v").value.value == [2, 4]


def arguments(src: str) -> list:
    """The arguments of the call that v is bound to."""
    op, _, _, *args = obj(mtpc(src), "v")["value"]["bound"]
    assert op == "call"
    return args


FONT = {"family": None, "style": "normal", "weight": 400}


@rule("parameters")
class TestAnArgumentLeftOut:
    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(func f ((font k)) k.size) (real|none v (f))", 16),
            ("(func f ((font k)) k.size) (real|none v (f (font_ (size 3))))", 3),
            ("(func f ((color k)) k.r) (real v (f))", 0),
        ],
    )
    def test_a_call_known_when_compiling(self, src, expected):
        assert value(src, "v") == expected

    @pytest.mark.parametrize(
        "param, left_out",
        [
            ("(real y 2)", ["lit", "real", 2]),
            ("(real y)", ["lit", "real", 0]),
            ("(string y 'ab')", ["lit", "string", "ab"]),
            ("(list[real] y {1 2})", ["lit", {"list": "real"}, [1, 2]]),
            ("(color y)", ["lit", "color", "#000000ff"]),
            ("(real|none y)", ["lit", "none", None]),
            ("(font y)", ["lit", "font", FONT | {"size": 16}]),
        ],
    )
    def test_the_mtpc_holds_the_default(self, param, left_out):
        before = f"(real a 1) (func f ((real t) {param}) (if (some? y) t 1)) (real|none v "
        assert arguments(before + "(f a))")[1] == left_out

    def test_a_font_written_as_an_argument(self):
        before = "(real a 1) (func f ((real t) (font k)) (+ t k.size)) "
        given = arguments(before + "(real|none v (f a (font_ (size 3))))")[1]
        assert given == ["lit", "font", FONT | {"size": 3}]

    def test_a_font_parameter_of_a_motif(self):
        d = mtpc("(motif m ((font k)) (text c 'a' (face k))) (scene s (m z))")
        assert free(d, "z", "k") == FONT | {"size": 16}

    def test_a_default_that_is_a_function(self):
        src = "(real a 1) (func f ((real t) (func[real real] g sind)) (g t)) (real v (f a))"
        assert arguments(src)[1][0] == "builtinfunc"

    def test_a_default_is_brought_into_the_interval_of_a_modular_type(self):
        src = "(real a 1) (func f ((real t) (angle y 400)) t) (real v (f a))"
        assert arguments(src)[1][2] == 40
