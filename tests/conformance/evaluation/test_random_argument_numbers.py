"""Conformance tests of the rule random-argument-numbers (docs/spec/evaluation.md)."""

from ..live import live
from ..support import raw_mtpc
from ._shared import Fraction, bits, drawn, numbers, pytest, rule

RANDOM = "(import rand rand) (rand-seed s 7) "


def color(*light, dark=None) -> list[int]:
    return [6, *(n for x in (*light, *(dark or light)) for n in bits(x))]


RED = color(1, 0, 0, 1)
HALF = color(0.5, 0.25, 0, 0.75)
BOTH = color(1, 0, 0, 1, dark=(0, 0, 1, 1))

# The type of a parameter, an argument, and the numbers of the argument.
CASES = [
    ("int", "3", numbers(3)),
    ("int", "-3", numbers(-3)),
    ("int", "0", [2, 0, 0]),
    ("int", "9007199254740993", numbers(2**53)),
    ("int", "123456789012345678901234567890", numbers(123456789012345678901234567890)),
    ("ratio", "1/3", numbers(1 / 3)),
    ("ratio", "-7/2", numbers(-3.5)),
    ("ratio", "4/2", numbers(2)),
    ("real", "3", numbers(3)),
    ("real", "0.1", numbers(0.1)),
    ("real", "1e-100", numbers(1e-100)),
    ("real", "-1e150", numbers(-1e150)),
    ("real", "(+ 0.1 0.2)", numbers(0.1 + 0.2)),
    ("real", "(* -1 0.0)", [2, 0, 0]),
    ("real", "1/3", numbers(Fraction(1, 3))),
    ("complex", "2", numbers(2)),
    ("complex", "2+0i", numbers(2)),
    ("complex", "2-3i", numbers(2 - 3j)),
    ("bool", "true", [1, 1]),
    ("bool", "false", [1, 0]),
    ("string", "''", [4, 0]),
    ("string", "'ab'", [4, 2, 97, 98]),
    ("string", "'é𝄞'", [4, 2, 0xE9, 0x1D11E]),
    ("point", "[1 -2.5]", [5, 2, *numbers(1), *numbers(-2.5)]),
    ("list[int]", "{1 2 3}", numbers([1, 2, 3])),
    ("list[real]", "(as list[real] {})", [5, 0]),
    ("list[real]", "{1 2.5}", numbers([1, 2.5])),
    ("list[point]", "{[1 2] [3 4]}", numbers([(1, 2), (3, 4)])),
    ("list[list[int]]", "{{1} {2 3}}", numbers([[1], [2, 3]])),
    ("list[string]", "{'a' 'b'}", numbers(["a", "b"])),
    ("list[int|none]", "{1 none}", numbers([1, None])),
    ("int|none", "none", [0]),
    ("int|none", "5", numbers(5)),
    ("angle", "370", numbers(10)),
    ("(modular int 0 7)", "-1", numbers(6)),
    ("color", "#'red'", RED),
    ("color", "#'ff0000'", RED),
    ("color", "(rgb 0.5 0.25 0 0.75)", HALF),
    ("color", "(light-dark #'red' #'blue')", BOTH),
    ("list[color]", "{#'red'}", [5, 1, *RED]),
    ("string|color", "'red'", numbers("red")),
    ("string|color", "#'red'", RED),
    ("point|list[real]", "[1 2]", numbers((1, 2))),
    ("point|list[real]", "{1 2 3}", numbers([1, 2, 3])),
    ("list[string|color]", "{'red' #'red'}", [5, 2, *numbers("red"), *RED]),
]


@rule("random-argument-numbers")
class TestEachKindOfValue:
    @pytest.mark.parametrize(("t", "x", "expected"), CASES)
    def test_an_argument_folded_and_one_computed_while_drawing(self, t, x, expected):
        """folded gets the value that the compiler computed, and drawn one that a variable holds."""
        page = live(
            RANDOM + f"(func f (({t} a)) (rand)) ({t} x free@{x})"
            f" (real folded (f {x})) (real drawn (f x))"
        )
        assert page["folded"] == drawn(7, 0, expected)
        assert page["drawn"] == drawn(7, 0, expected)

    @pytest.mark.parametrize(("t", "x", "expected"), [c for c in CASES if "none" not in c[0]])
    def test_an_item_of_a_list(self, t, x, expected):
        page = live(
            RANDOM + f"({t} x free@{x})"
            f" (real v (sum (map (as list[{t}] {{x}}) (fn ((({t}) a)) (rand)))))"
        )
        assert page["v"] == drawn(7, 0, expected)

    def test_a_seed_as_a_number(self):
        page = live(RANDOM + "(func f ((rand-seed a)) (rand)) (real v (f s)) (real w (f 7))")
        assert page["v"] == page["w"] == drawn(7, 0, numbers(7))
        page["s"] = 8
        assert (page["v"], page["w"]) == (drawn(8, 0, numbers(8)), drawn(8, 0, numbers(7)))

    @pytest.mark.parametrize(
        ("e", "start"),
        [
            ("(+ X 0.2)", 0.1),
            ("(/ X 3)", 1),
            ("(sin X)", 1.25),
            ("(sqrt (abs X))", 2),
            ("(^ (abs X) 0.3)", 7),
            ("(* X 0)", -5),
        ],
    )
    def test_a_result_folded_and_the_same_one_computed_while_drawing(self, e, start):
        folded, read = e.replace("X", str(start)), e.replace("X", "k")
        page = live(
            RANDOM + f"(func f ((real|none a)) (rand)) (real k {start})"
            f" (real folded (f {folded})) (real drawn (f {read}))"
        )
        assert page["folded"] == page["drawn"]


@rule("random-argument-numbers")
class TestObjects:
    def ids(self, src):
        return {o["name"]: i for i, o in enumerate(raw_mtpc(src)["objects"])}

    def test_a_shape_has_its_id(self):
        src = (
            RANDOM + "(func f ((shape a)) (rand)) (scene sc (circle c) (circle d) (group g))"
            " (real u (f c)) (list[real] v (map {c d g} f))"
        )
        page, ids = live(src), self.ids(src)
        assert page["u"] == drawn(7, 0, [8, ids["c"]])
        assert page["v"] == [drawn(7, 0, [8, ids[n]]) for n in "cdg"]
        page["c.r"] = 5
        assert page["u"] == drawn(7, 0, [8, ids["c"]])

    def test_a_declared_record_has_its_id(self):
        src = (
            RANDOM + "(func f ((record a)) (rand)) (record p (real k 1)) (record q (real k 1))"
            " (real u (f p)) (real v (f q))"
        )
        page, ids = live(src), self.ids(src)
        assert page["u"] == drawn(7, 0, [8, ids["p"]])
        assert page["v"] == drawn(7, 0, [8, ids["q"]])

    def test_a_record_made_by_rec_has_the_numbers_of_its_attributes(self):
        page = live(
            RANDOM + "(func f ((record a)) (rand)) (real z 2)"
            " (real u (f (rec (real k const@1) (color c const@#'red'))))"
            " (real v (f (rec (real k (* 2 z)))))"
        )
        k = numbers("k")
        assert page["u"] == drawn(7, 0, [9, 2, *k, *numbers(1), *numbers("c"), *RED])
        assert page["v"] == drawn(7, 0, [9, 1, *k, *numbers(4)])

    def test_a_font_has_the_numbers_of_its_parts(self):
        page = live(
            RANDOM + "(func f ((font a)) (rand)) (font g (family 'serif') (size 12))"
            " (font h (family 'serif') (size 12)) (real u (f g)) (real v (f h))"
            " (real w (f (font_ (family 'serif') (size 12))))"
        )
        parts = [n for x in ("serif", "normal", 400, 12) for n in numbers(x)]
        assert page["u"] == page["v"] == page["w"] == drawn(7, 0, [7, *parts])

    def test_a_value_of_an_interface(self):
        src = (
            RANDOM + "(func f ((positioned a)) (rand)) (point p [1 2]) (scene sc (circle c))"
            " (real u (f [1 2])) (real v (f p)) (real w (f c))"
        )
        page, ids = live(src), self.ids(src)
        assert page["u"] == page["v"] == drawn(7, 0, numbers((1, 2)))
        assert page["w"] == drawn(7, 0, [8, ids["c"]])


@rule("random-argument-numbers")
class TestEqualValues:
    @pytest.mark.parametrize(
        ("t", "a", "b"),
        [
            ("real", "0", "(* -1 0.0)"),
            ("real", "1/3", "0.3333333333333333"),
            ("complex", "2", "2+0i"),
            ("int|real", "2", "2.0"),
            ("ratio", "1/2", "2/4"),
            ("color", "#'navy'", "#'000080'"),
        ],
    )
    def test_equal_values_have_the_same_random_value(self, t, a, b):
        page = live(
            RANDOM + f"(func f (({t} a)) (rand)) (real u (f {a})) (real v (f {b}))"
            f" (bool same (= (as {t} {a}) (as {t} {b})))"
        )
        assert page["same"] is True
        assert page["u"] == page["v"]
