"""Conformance tests of the rules library-files, style-file, colors-file, eases-file, marks-file,
math-file, geometry-file, strings-file and animations-file (docs/spec/stdlib.md)."""

import math
import re
from random import Random

import pytest

from mathterpiece.nodes import Form, Name
from mathterpiece.parse import parse

from ..live import live
from ..support import ROOT, SPEC, accepted, compile_error, mtpc, obj, value

rule = pytest.mark.rule
LIBRARY = ROOT / "mathterpiece" / "stdlib"
FILES = ["style", "colors", "eases", "marks", "math", "geometry", "strings", "animations"]


def stated(label: str) -> str:
    """The first mtp source in the text of a rule."""
    text = (SPEC / "stdlib.md").read_text(encoding="utf-8")
    body = re.search(rf"^````\{{rule\}} {label}\n(.*?)^````$", text, re.M | re.S)[1]
    return re.search(r"^```mtp\n(.*?)^```$", body, re.M | re.S)[1]


def held(file: str) -> tuple:
    return parse((LIBRARY / f"{file}.mtp").read_text(encoding="utf-8"))


def declared(forms: tuple) -> set[str]:
    """The names declared by the forms of a file."""
    return {n for f in forms for n in [named(f)] if n}


def named(form: Form) -> str | None:
    """The name that a declaration declares."""
    return ".".join(form.items[1].parts) if isinstance(form.items[1], Name) else None


@rule("library-files")
class TestLibraryFiles:
    def test_the_files_written_in_mtp(self):
        assert sorted(p.name for p in LIBRARY.iterdir()) == sorted(f"{f}.mtp" for f in FILES)

    @pytest.mark.parametrize("file", FILES)
    def test_each_is_a_file_to_import(self, file):
        accepted(f"(import {file})")

    def test_no_other(self):
        compile_error("(import shapes)")

    def test_no_name_without_an_import(self):
        compile_error("(real v (sigmoid 0))")
        assert value("(import math sigmoid) (real v (sigmoid 0))", "v") == 0.5
        assert value("(import math) (real v (math.sigmoid 0))", "v") == 0.5


@pytest.mark.parametrize(
    "file",
    [
        pytest.param("style", marks=rule("style-file")),
        pytest.param("colors", marks=rule("colors-file")),
        pytest.param("eases", marks=rule("eases-file")),
        pytest.param("math", marks=rule("math-file")),
        pytest.param("geometry", marks=rule("geometry-file")),
        pytest.param("strings", marks=rule("strings-file")),
        pytest.param("animations", marks=rule("animations-file")),
    ],
)
def test_the_file_holds_exactly_the_declarations_of_its_rule(file):
    assert held(file) == parse(stated(f"{file}-file"))


# The parameters of each motif of the file marks, with their defaults.
MARKS = {
    "axes": {
        "left": -10,
        "right": 10,
        "bottom": -10,
        "top": 10,
        "ticks": None,
        "numbers": True,
        "stroke": None,
        "arrows": False,
    },
    "grid": {
        "left": -10,
        "right": 10,
        "bottom": -10,
        "top": 10,
        "step": 1,
        "stroke": None,
        "stroke-opacity": 0.25,
    },
    "angle-mark": {"from": 0, "to": 90, "r": 22, "label": "", "stroke": None},
    "measure": {"from": [0, 0], "to": [1, 0], "label": "", "stroke": None},
}


@rule("marks-file")
class TestMarksFile:
    def test_its_declarations(self):
        forms = held("marks")
        assert parse("(import style ink)")[0] in forms
        assert parse(stated("marks-file"))[0] in forms
        kinds = {named(f): f.items[0].parts[0] for f in forms[1:]}
        assert kinds == {**dict.fromkeys(MARKS, "motif"), "tick-gap": "func"}
        assert len(forms) == 6

    @pytest.mark.parametrize("motif", MARKS)
    def test_the_parameters_of_each_motif_and_their_defaults(self, motif):
        source = f"(import marks {motif}) (scene s ({motif} m)) (canvas c s)"
        shape = obj(mtpc(source), "m")
        for name, default in MARKS[motif].items():
            slot = shape["attrs"][name]
            assert slot.get("free", slot.get("const")) == default, name
        accepted(
            f"(import marks {motif}) (scene s ({motif} m (x 2) (y 1) (defaults (stroke-width 2))))"
        )

    @pytest.mark.parametrize(
        ("motif", "argument"),
        [("grid", "(step 0)"), ("angle-mark", "(r -1)"), ("grid", "(stroke-opacity 2)")],
    )
    def test_the_conditions_of_the_parameters(self, motif, argument):
        compile_error(f"(import marks {motif}) (scene s ({motif} m {argument}))")

    @pytest.mark.parametrize(
        ("span", "gap"), [(10, 2), (20, 5), (1, 0.2), (7, 2), (50, 10), (0.3, 0.1)]
    )
    def test_the_spacing_of_ticks(self, span, gap):
        source = f"(import marks tick-gap) (real|none v (tick-gap {span}))"
        assert value(source, "v") == pytest.approx(gap)


def close(file: str, expr: str, expected, t: str = "real") -> None:
    """The value of an expression, after an import of the names of a file that it holds."""
    names = [n for n in sorted(declared(held(file))) if re.search(rf"(?<![\w-]){n}(?![\w-])", expr)]
    found = value(f"(import {file} {' '.join(names)}) ({t}|none v {expr})", "v")
    if isinstance(expected, (tuple, list)):
        assert list(found) == pytest.approx(list(expected), abs=1e-12)
    elif isinstance(expected, float):
        assert found == pytest.approx(expected, abs=1e-12)
    else:
        assert found == expected


EASES = ["cubic", "spring", "bounce", "elastic", "back"]


@rule("eases-file")
class TestEases:
    @pytest.mark.parametrize("ease", EASES)
    @pytest.mark.parametrize("way", ["in", "out", "in-out"])
    def test_each_goes_from_0_to_1(self, ease, way):
        close("eases", f"({ease}-{way} 0)", 0.0)
        close("eases", f"({ease}-{way} 1)", 1.0)

    @pytest.mark.parametrize("ease", EASES)
    @pytest.mark.parametrize("t", [0.1, 0.35, 0.8])
    def test_the_in_ease_and_the_in_out_ease_follow_from_the_out_ease(self, ease, t):
        imports = f"(import eases {ease}-in {ease}-out {ease}-in-out)"

        def at(expr):
            return value(f"{imports} (real v {expr})", "v")

        assert at(f"({ease}-in {t})") == pytest.approx(1 - at(f"({ease}-out {1 - t})"))
        half = (
            at(f"({ease}-in {2 * t})") / 2 if t < 0.5 else (1 + at(f"({ease}-out {2 * t - 1})")) / 2
        )
        assert at(f"({ease}-in-out {t})") == pytest.approx(half)

    def test_an_ease_of_a_movement(self):
        accepted(
            "(import eases cubic-in-out) (real k 0) (button b (move k (to 1) (ease cubic-in-out)))"
        )


@rule("math-file")
@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("(smoothstep 2 4 1)", 0),
        ("(smoothstep 2 4 3)", 0.5),
        ("(smoothstep 2 4 9)", 1),
        ("(smoothstep 2 2 3)", None),
        ("(mean {1 2 6})", 3),
        ("(mean (as list[real] {}))", None),
        ("(sigmoid 0)", 0.5),
        ("(sigmoid 2)", 1 / (1 + math.exp(-2))),
        ("(rescaled 3 2 4 10 20)", 15),
        ("(rescaled 3 2 2 10 20)", None),
        ("(factorial 0)", 1),
        ("(factorial 20)", math.factorial(20)),
        ("(binomial 10 3)", 120),
        ("(binomial 3 10)", 0),
        ("(gcd 0 0)", 0),
        ("(gcd 12 -18)", 6),
        ("(gcd -7 0)", 7),
        (f"(gcd {3 * 2**200} {9 * 5**80})", 3),
    ],
)
def test_the_functions_of_the_file_math(expr, expected):
    close("math", expr, expected)


@rule("math-file")
def test_the_deepest_gcd():
    """Two consecutive Fibonacci numbers take the most steps."""
    a, b = 1, 1
    while a + b < 10**150:
        a, b = b, a + b
    close("math", f"(gcd {a} {b})", 1)


@rule("geometry-file")
@pytest.mark.parametrize(
    ("expr", "expected", "t"),
    [
        ("(dot [1 2] [3 4])", 11, "real"),
        ("(cross [1 0] [0 1])", 1, "real"),
        ("(normalized [3 4])", (0.6, 0.8), "point"),
        ("(normalized [0 0])", None, "point"),
        ("(midpoint [0 0] [4 2])", (2, 1), "point"),
        ("(rotated [2 1] 0)", (2, 1), "point"),
        ("(rotated [2 1] 90)", (-1, 2), "point"),
        ("(rotated [2 1] -90)", (1, -2), "point"),
        ("(rotated [2 0] 60)", (1, math.sqrt(3)), "point"),
        ("(rotated [2 1] 450)", (-1, 2), "point"),
        ("(rotated [2 1] 180 [1 1])", (0, 1), "point"),
        ("(rotated [3 1] 90 [1 1])", (1, 3), "point"),
        ("(rotated [1 1] 37 [1 1])", (1, 1), "point"),
        ("(circumcenter [0 0] [4 0] [0 2])", (2, 1), "point"),
        ("(circumcenter [0 0] [1 1] [2 2])", None, "point"),
        ("(has-point? {[0 0] [1 2]} [1 2])", True, "bool"),
        ("(has-point? {[0 0] [1 2]} [2 1])", False, "bool"),
    ],
)
def test_the_functions_of_the_file_geometry_on_points(expr, expected, t):
    """web/test/conformance/stdlib.test.ts tests those on segments and circles."""
    close("geometry", expr, expected, t)


@rule("strings-file")
@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("(subscript 12)", "₁₂"),
        ("(subscript -305)", "₋₃₀₅"),
        ("(subscript 0)", "₀"),
        ("(superscript 2)", "²"),
        ("(superscript -10)", "⁻¹⁰"),
        ("(concat 'x' (superscript 2))", "x²"),
    ],
)
def test_the_functions_of_the_file_strings(expr, expected):
    close("strings", expr, expected, "string")


def luminance(color) -> float:
    def linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(int(color[i : i + 2], 16) / 255) for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@rule("style-file")
def test_each_of_the_eight_colors_has_a_contrast_of_3_to_1_with_paper():
    colors = dict(
        re.findall(r"\(color ([a-z0-9-]+) const@\(light-dark (.*?)\)\)", stated("style-file"))
    )
    pairs = {n: re.findall(r"#'([0-9a-f]{6})'", v) for n, v in colors.items()}
    for name in ["red", "orange", "yellow", "green", "teal", "blue", "purple", "pink"]:
        for page in (0, 1):
            a, b = sorted((luminance(pairs[name][page]), luminance(pairs["gray-0"][page])))
            assert (b + 0.05) / (a + 0.05) >= 3, (name, page)


@rule("geometry-file")
class TestSnapping:
    @pytest.mark.parametrize(
        ("call", "expected"),
        [
            ("(snapped [1 1] [1 1.05] 0.1)", (1, 1.05)),
            ("(snapped [1 1] [1 1.25] 0.1)", (1, 1)),
            # A point exactly at the distance counts.
            ("(snapped [0 0] [3 4] 5)", (3, 4)),
            ("(snapped [1 1] {[5 5] [1 1.05] [1 0.99]} 0.1)", (1, 0.99)),
            ("(snapped [1 1] {[5 5]} 0.1)", (1, 1)),
            ("(snapped [1 1] {} 0.1)", (1, 1)),
            ("(snapped-to-grid [0.6 -1.3] 0.5)", (0.5, -1.5)),
            ("(snapped-to-grid [0.6 -1.3] 0.5 0.1)", (0.6, -1.3)),
            ("(snapped-to-grid [0.52 1.01] 0.5 0.1)", (0.5, 1)),
        ],
    )
    def test_the_value(self, call, expected):
        got = value(f"(import geometry snapped snapped-to-grid) (point v {call})", "v")
        assert tuple(map(float, got)) == pytest.approx(expected)

    def test_a_drag_that_snaps(self):
        src = (
            "(import geometry snapped) (scene s (circle a) (circle b (x 3)) (circle c (y 3)))"
            " (canvas v s (on-drag a (as q) (jump a.pos (snapped q {b.pos c.pos} 0.2))))"
        )
        accepted(src)


def meets(a, b, lo, hi) -> list:
    p, q, lo, hi = (f"[{x!r} {y!r}]" for x, y in (a, b, lo, hi))
    src = (
        f"(import geometry segment-box-meet) (scene s (line a (from {p}) (to {q})))"
        f" (list[point] v (segment-box-meet a {lo} {hi}))"
    )
    return [tuple(map(float, point)) for point in live(src)["v"]]


@rule("geometry-file")
class TestSegmentBoxMeet:
    @pytest.mark.parametrize(
        ("a", "b", "expected"),
        [
            # From the inside out, through, inside, and past the box.
            ((0, 0), (4, 0), [(2, 0)]),
            ((4, 0), (0, 0), [(2, 0)]),
            ((-4, 0), (4, 0), [(-2, 0), (2, 0)]),
            ((4, 0), (-4, 0), [(2, 0), (-2, 0)]),
            ((0, 0), (1, 0.5), []),
            ((5, 5), (6, 7), []),
            ((-4, 0), (-3, 0), []),
            # Parallel to two sides, inside, outside and along a side.
            ((0, -5), (0, 5), [(0, -1), (0, 1)]),
            ((3, -5), (3, 5), []),
            ((-4, 1), (4, 1), [(-2, 1), (2, 1)]),
            # Through a corner, and touching one.
            ((0, 0), (4, 2), [(2, 1)]),
            ((1, 2), (3, 0), [(2, 1), (2, 1)]),
            # An end on the edge, and a segment with no length.
            ((0, 0), (2, 0), [(2, 0)]),
            ((1, 1), (1, 1), []),
        ],
    )
    def test_the_points(self, a, b, expected):
        assert meets(a, b, (-2, -1), (2, 1)) == [pytest.approx(point) for point in expected]

    def test_each_point_is_on_the_edge_and_on_the_segment(self):
        random = Random(1)
        for _ in range(60):
            a, b = ((random.uniform(-4, 4), random.uniform(-3, 3)) for _ in range(2))
            inside = [abs(x) < 2 and abs(y) < 1 for x, y in (a, b)]
            points = meets(a, b, (-2, -1), (2, 1))
            if inside[0] != inside[1]:
                assert len(points) == 1
            else:
                assert len(points) in ((0,) if inside[0] else (0, 2))
            for x, y in points:
                assert max(abs(x) / 2, abs(y)) == pytest.approx(1)
                assert math.dist(a, (x, y)) + math.dist((x, y), b) == pytest.approx(math.dist(a, b))
