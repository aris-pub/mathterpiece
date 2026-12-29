"""What the rules of docs/spec/types.md, well-formedness.md and data-model.md make the page hold:
the values that an accepted source gives, before and after writes."""

import re

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule


@rule("what-a-type-is")
class TestATypeIsASetOfValues:
    @pytest.mark.parametrize(
        ("declared", "written", "held"),
        [
            ("(real k 1 (>= 0) (<= 5))", [-3, 9, 2.5], [0, 5, 2.5]),
            ("(int k 1 (>= 0))", [-3, 2.4, 2.6], [0, 2, 3]),
            ("((string (one-of 'a' 'b')) k 'a')", ["b", "c", "a"], ["b", "b", "a"]),
            ("((list[real] (length 2)) k {1 2})", [[3, 4], [5], [6, 7]], [[3, 4], [3, 4], [6, 7]]),
            ("(angle k 0)", [370, -10, 90], [10, 350, 90]),
        ],
    )
    def test_a_container_holds_only_values_of_its_type(self, declared, written, held):
        page = live(declared)
        found = []
        for v in written:
            page["k"] = v
            found.append(page["k"])
        assert found == held

    def test_a_value_may_belong_to_many_types(self):
        page = live("(int n 3) (ratio q n) (real r n) (complex z n) (real|string u n)")
        assert page.values("q", "r", "z", "u") == [3, 3, 3 + 0j, 3]


@rule("where-types-are-written")
class TestWhereTypesAreWritten:
    def test_a_type_in_each_place_where_one_is_expected(self):
        page = live(
            "(type small real (>= 0) (<= 1)) (interface round (small r))"
            " (func[small] half ((small x)) (/ x 2)) (real|string u 0.4)"
            " (scene s (circle c (r 0.8))) (var held circle c)"
            " (small a (half (min 1 held.r))) (bool b (is u small)) (real d (as small 1))"
        )
        assert page.values("a", "b", "d") == [0.4, True, 1]
        page["u"] = 3
        assert page["b"] is False


@rule("subtypes")
class TestSubtypes:
    @pytest.mark.parametrize(
        ("wide", "narrow", "value", "held"),
        [
            ("real", "int", "3", 3),
            ("real|none", "real", "2.5", 2.5),
            ("(real (>= 0))", "(real (>= 1))", "4", 4),
            ("list[real]", "list[int]", "{1 2}", [1, 2]),
            ("string", "(string (one-of 'a' 'b'))", "'b'", "b"),
            ("shape", "circle", "c", "c"),
        ],
    )
    def test_a_value_of_a_subtype_goes_where_the_supertype_is_expected(
        self, wide, narrow, value, held
    ):
        scene = "(scene s (circle c)) "
        source = scene + (
            f"(var a {narrow} {value}) (var b {wide} a)"
            if narrow == "circle"
            else f"({narrow} a {value}) ({wide} b a)"
        )
        assert live(source)["b"] == held
        swapped = (
            f"(var a {wide} {value}) (var b {narrow} a)"
            if narrow == "circle"
            else f"({wide} a {value}) ({narrow} b a)"
        )
        compile_error(scene + swapped)


@rule("conversions")
class TestConversions:
    def test_a_value_keeps_its_type_where_another_type_is_expected(self):
        # The types are int, real, string, and string: nothing turned the 3 into a text.
        page = live(
            "(real|string u 3) (string t f'{u}') (bool number (is u real)) (string s (type-of 3))"
        )
        assert page.values("u", "t", "number", "s") == [3, "3.0", True, "int"]

    def test_a_form_that_asks_for_another_type(self):
        page = live("(real k 2.6) (int n (round k)) (string s (fmt n)) (point p [k n])")
        assert page.values("n", "s", "p") == [3, "3", [2.6, 3]]


@rule("known-lengths")
class TestKnownLengths:
    @pytest.mark.parametrize(
        ("listed", "n"),
        [
            ("{k 1 2}", 3),
            ("(if (> k 0) {1 2} {k 4})", 2),
            ("(pair k)", 2),
            ("g.r", 3),
            ("(map {k k k k} (fn x (* 2 x)))", 4),
            ("(joined {k} {k k})", 3),
            ("(repeated k 5)", 5),
            ("(slice {k 1 2 3} 1 3)", 2),
            ("(range 0 7)", 7),
        ],
    )
    def test_the_list_has_that_length_whatever_is_written(self, listed, n):
        scene = "(scene s (group g (circle a) (circle b) (circle c (r 2)))) "
        page = live(
            f"(real k 1) (func pair ((real x)) {{x (* 2 x)}}) {scene}"
            f"(list[real] xs {listed}) (int n xs.length) (real last (. {listed} {n - 1}))"
        )
        for k in (1, -4, 0, 1e9):
            page["k"] = k
            assert page["n"] == n and len(page["xs"]) == n
            assert page["last"] == page["xs"][-1]

    def test_every_item_of_a_list_of_lists(self):
        page = live("(real k 1) (list xs {{1 k} {k 2}}) (real v (. (or? (. xs 0) {0 0}) 1))")
        assert page["v"] == 1


@rule("choice-types")
class TestChoiceTypes:
    def test_its_values_are_the_choices_that_meet_its_other_conditions(self):
        page = live("((real (one-of 1 2 3) (>= 2)) k) (button b (jump k 3))")
        assert page["k"] == 2
        for v, held in ((1, 2), (3, 3), (2.5, 3), (2, 2)):
            page["k"] = v
            assert page["k"] == held


@rule("motif-and-variant-types")
class TestMotifAndVariantTypes:
    def test_a_variant_is_a_shape_of_the_kind_in_its_body(self):
        page = live(
            "(variant square ((nonneg side 1)) (rect_ (width side) (height side) (fill #'red')))"
            " (func area ((rect q)) (* q.width q.height))"
            " (scene s (square a (side 3)) (square b (x 5))) (canvas v s)"
            " (real x (area a)) (real y (area b)) (button go (jump a.side 4))"
        )
        assert page.values("x", "y", "a.width", "b.x") == [9, 1, 3, 5]
        page.press("go")
        assert page.values("x", "a.width", "a.height") == [16, 4, 4]
        assert page.drawn("a") and page.drawn("b")

    def test_the_default_that_the_body_sets_wins(self):
        page = live(
            "(variant dot () (circle_ (r 3) (fill #'red')))"
            " (scene s (group g (defaults (fill #'blue') (opacity 0.5)) (dot d) (circle c)))"
        )
        assert page["d.fill"] == "#ff0000ff" and page["c.fill"] == "#0000ffff"
        assert page.values("d.opacity", "c.opacity") == [0.5, 0.5]

    def test_a_motif_is_no_other_type(self):
        page = live(
            "(motif m () (circle face)) (scene s (m a) (circle c)) (var u shape a)"
            " (bool x (is u m)) (bool y (is u circle)) (button b (jump u c))"
        )
        assert page.values("x", "y") == [True, False]
        page.press("b")
        assert page.values("x", "y") == [False, True]


@rule("none-only-where-allowed")
class TestNoneOnlyWhereAllowed:
    def test_a_call_with_an_argument_that_is_none(self):
        page = live(
            "(real|none k 2) (func f ((real x)) (+ x 1)) (real|none v (f k)) (real|none w (* k 3))"
        )
        assert page.values("v", "w") == [3, 6]
        page["k"] = None
        assert page.values("v", "w") == [None, None]

    def test_a_shape_with_an_attribute_that_is_none(self):
        page = live(
            "(real|none k 2 (>= 0)) (scene s (circle|none c (r k)) (circle d)) (canvas v s)"
            " (bool there (some? c)) (real|none x c.x)"
        )
        assert (page.exists("c"), page["there"], page["x"], page.drawn("c")) == (
            True,
            True,
            0,
            True,
        )
        page["k"] = None
        assert (page.exists("c"), page["there"], page["x"], page.drawn("c")) == (
            False,
            False,
            None,
            False,
        )
        assert page.drawn("d")


@rule("none-without-ranges")
class TestNoneWithoutRanges:
    @pytest.mark.parametrize(
        ("expr", "values"),
        [
            ("(or? (first {k 5} (fn x (> x 4))) -1)", {1: 5, 9: 9}),
            ("(min {k 3})", {1: 1, 9: 3}),
            ("(max {k 3} (key (fn x (- x))))", {1: 1, 9: 3}),
            ("(. {k 3} -2)", {1: 1, 9: 9}),
            ("(. {10 20 30} i)", {0: 10, 1: 20, 2: 30, 7: 30}),
            ("(. (. g i) 'r')", {0: 1, 1: 2, 2: 3, 7: 3}),
            ("(. (. g which) 'r')", {0: 1}),
        ],
    )
    def test_the_value_is_never_none(self, expr, values):
        page = live(
            "(real k 1) (int i 0 (>= 0) (<= 2)) ((string (one-of 'a' 'b')) which 'a')"
            f" (scene s (group g (circle a) (circle b (r 2)) (circle c (r 3)))) (real v {expr})"
        )
        for k, expected in values.items():
            page["i" if " i)" in expr else "k"] = k
            assert page["v"] == expected
        page["which"] = "b"
        assert page["v"] == (2 if "which" in expr else page["v"])

    def test_the_value_is_none_where_no_range_keeps_it_from_that(self):
        page = live("(int i 0) (list[real] xs {1 2}) (real|none v (. xs i)) (real|none m (min xs))")
        assert page.values("v", "m") == [1, 1]
        page["i"] = 5
        page["xs"] = []
        assert page.values("v", "m") == [None, None]


@rule("constraint-proof")
class TestConstraintProof:
    @pytest.mark.parametrize(
        ("declared", "expr", "condition"),
        [
            ("(real k 1 (>= 0) (<= 3))", "(+ k 1)", "(>= 1) (<= 4)"),
            ("(real k 1 (> 0))", "(* k k)", "(>= 0)"),
            ("(int k 1 (>= 0) (<= 3))", "(- 5 k)", "(>= 2) (<= 5)"),
            ("(real k 1)", "(abs k)", "(>= 0)"),
            ("(real k 1)", "(sin k)", "(>= -1) (<= 1)"),
            ("(real k 1)", "(min 5 (max 0 k))", "(>= 0) (<= 5)"),
            ("(real k 1 (>= 1) (<= 2))", "(/ 6 k)", "(>= 3) (<= 6)"),
        ],
    )
    def test_the_condition_holds_for_every_value_written(self, declared, expr, condition):
        page = live(f"{declared} (real v {expr} {condition})")
        bounds = [float(c) for c in re.findall(r"[<>]= (-?[\d.]+)", condition)]
        for k in (-1e150, -7, -1, -0.5, 0, 0.3, 1, 1.5, 2, 3, 40, 1e150):
            page["k"] = k
            v = page["v"]
            assert bounds[0] <= v and (len(bounds) < 2 or v <= bounds[1]), (k, v)


@rule("unproved-conditions")
class TestUnprovedConditions:
    def test_a_container_that_may_be_none_is_none_where_its_value_breaks_the_condition(self):
        page = live(
            "(real k 1) (real|none v (- k 2) (>= 0)) (type up real|none (>= 0))"
            " (func[up] f ((real x)) x)"
            " (real|none w (f k))"
        )
        assert page.values("v", "w") == [None, 1]
        page["k"] = 5
        assert page.values("v", "w") == [3, 5]
        page["k"] = -5
        assert page.values("v", "w") == [None, None]

    def test_a_write_known_only_while_drawing_is_brought_into_the_conditions(self):
        page = live("(real j 9) (real k 1 (<= 3)) (button b (jump k j))")
        page.press("b")
        assert page["k"] == 3


@rule("if-narrowing")
@rule("narrowed-reads")
class TestNarrowing:
    @pytest.mark.parametrize(
        ("expr", "f"),
        [
            ("(if (> k 0) (/ 1 k) 0)", lambda k: 1 / k if k > 0 else 0),
            ("(if (>= k 0) (sqrt k) (sqrt (- k)))", lambda k: abs(k) ** 0.5),
            (
                "(cond ((< k -1) (/ 1 k)) ((> k 1) (/ 2 k)) (else 0))",
                lambda k: 1 / k if k < -1 else 2 / k if k > 1 else 0,
            ),
            ("(if (> k 0) (if (< k 1) (/ 1 k) 1) 1)", lambda k: 1 / k if 0 < k < 1 else 1),
        ],
    )
    def test_the_branch_runs_only_for_the_values_that_it_was_proved_for(self, expr, f):
        # The declared type holds no none, so a value of none would be an error of the prover.
        page = live(f"(real k 1) (real v {expr})")
        for k in (-1e9, -2, -1, -0.25, 0, 0.25, 0.5, 1, 3, 1e9):
            page["k"] = k
            assert page["v"] == pytest.approx(f(k), rel=1e-12)

    def test_a_name_computed_before_the_if_keeps_its_range(self):
        compile_error("(real k 1) (real v (let ((q k)) (if (> k 0) (/ 1 q) 0)))")
        page = live("(real k 1) (real|none v (let ((q (* 2 k))) (if (> k 0) (/ 1 q) 0)))")
        page["k"] = 4
        assert page["v"] == 1 / 8


@rule("discrete-targets")
class TestDiscreteTargets:
    def test_a_movement_of_no_duration_writes_any_value(self):
        page = live(
            "(string t 'a') (bool q false) (scene s (circle c) (circle d)) (var u circle c)"
            " (button b (at-once (jump t 'b') (jump q true) (jump u d)))"
        )
        page.press("b")
        assert page.values("t", "q", "u") == ["b", True, "d"]

    @pytest.mark.parametrize(
        ("declared", "end", "half"),
        [
            ("(real k 0)", "4", 2),
            ("(real|none k 0)", "4", 2),
            ("(point k [0 0])", "[2 4]", [1, 2]),
            ("(list[real] k {0 0})", "{2 4}", [1, 2]),
            (
                "(color k #'000000')",
                "#'ffffff'",
                "color(srgb 0.5 0.5 0.5 / 1)",
            ),
        ],
    )
    def test_a_movement_with_a_duration_goes_through_the_values_between(self, declared, end, half):
        page = live(f"{declared} (button b (move k (to {end}) (duration 1)))")
        page.press("b")
        page.wait(0.5, step=0.5)
        assert page["k"] == (half if isinstance(half, str) else pytest.approx(half))


SMALL = "(type small (real (>= 0) (<= 3))) (list[small] xs {1 2}) "
BIG = "(type big (real (> 0) (< 3))) (list[big] xs {1 2}) "


@rule("writes-to-conditions", "target-containers")
class TestAWriteToAnItem:
    """The conditions of the type of the items of a list hold for a write to one item."""

    @pytest.mark.parametrize(
        ("src", "written", "held"),
        [
            (SMALL, 9, [1, 3]),
            (SMALL, -9, [1, 0]),
            (SMALL, 2.5, [1, 2.5]),
            (BIG, 9, [1, 2]),
            (BIG, 2.5, [1, 2.5]),
            ("(func[angle] f ((real x)) x) (list[angle] xs {(f 1) (f 2)}) ", 370, [1, 10]),
        ],
    )
    def test_of_a_list(self, src, written, held):
        page = live(src + "(real k 0) (button b (jump xs[1] k))".replace("k 0", f"k {written}"))
        page.press("b")
        assert page["xs"] == pytest.approx(held)

    def test_beyond_the_number_limit(self):
        page = live("(list[real] xs {1 2}) (real k 1e100) (button b (jump xs[1] (* k k)))")
        page.press("b")
        assert page["xs"] == [1, 1e150]

    def test_of_a_point_in_a_list(self):
        page = live("(list[point] ps {[1 2] [3 4]}) (real k 7) (button b (jump ps[1][0] k))")
        page.press("b")
        assert page["ps"] == [[1, 2], [7, 4]]

    def test_a_movement_of_an_int_item_writes_ints(self):
        page = live(
            "(list[int] xs {1 2}) (button b (move xs[1] (to 5) (duration 1) (ease (fn t t))))"
        )
        page.press("b")
        seen = set()
        for _ in range(22):
            page.wait(0.05)
            seen.add(tuple(page["xs"]))
        assert seen <= {(1, 2), (1, 3), (1, 4), (1, 5)}
        assert (1, 3) in seen
        assert page["xs"] == [1, 5]


@rule("may-evaluate-to-none", "expressions-that-evaluate-to-none")
class TestARangeThatMayBeNone:
    """A range is none for a gap of 0, a num below 0 and more than 1,000,000 items."""

    @pytest.mark.parametrize(
        ("declared", "call", "written", "count"),
        [
            ("(real g 1)", "(range 0 10 (gap g))", 0, None),
            ("(real g 1)", "(range 0 10 (gap g))", -1, 0),
            ("(real g 1)", "(range 0 10 (gap g))", 1e-7, None),
            ("(int g 1)", "(range 0 10 (num g))", -1, None),
            ("(int g 1)", "(range 0 10 (num g))", 1000001, None),
            ("(int g 1)", "(range 0 g)", 1000001, None),
            ("(int g 1)", "(range 0 g)", 1000, 1000),
        ],
    )
    def test_its_type_includes_none(self, declared, call, written, count):
        compile_error(f"{declared} (int n (let ((xs {call})) xs.length))")
        page = live(f"{declared} (int|none n (let ((xs {call})) xs.length))")
        page["g"] = written
        assert page["n"] == count

    @pytest.mark.parametrize(
        ("declared", "call", "written", "count"),
        [
            ("(real g 1 (>= 0.5))", "(range 0 10 (gap g))", 0, 20),
            ("(int g 1 (>= 0) (<= 1000000))", "(range 0 10 (num g))", 5, 5),
            ("(int g 1 (<= 1000000))", "(range 0 g)", 1000001, 1000000),
            ("(int g -1 (>= -1000))", "(range 0 g (gap -1))", -2000, 1000),
        ],
    )
    def test_its_type_without_none(self, declared, call, written, count):
        page = live(f"{declared} (int n (let ((xs {call})) xs.length))")
        page["g"] = written
        assert page["n"] == count


@rule("mtpc-values")
class TestAValueOfAUnion:
    """Each value of a union, as a free value, a const one and one worked out while drawing."""

    @pytest.mark.parametrize(
        ("type_", "value", "held"),
        [
            ("real|string", "'a'", "a"),
            ("real|string", "2.5", 2.5),
            ("real|string|none", "none", None),
            ("string|color", "'red'", "red"),
            ("string|color", "#'red'", "#ff0000ff"),
            ("real|bool", "true", True),
            ("real|point", "[1 2]", [1, 2]),
            ("real|list[real]", "{1 2}", [1, 2]),
            ("list[real|string]", "{1 'a'}", [1, "a"]),
        ],
    )
    def test_is_held_however_it_is_given(self, type_, value, held):
        page = live(
            f"(bool on true) ({type_} a {value}) ({type_} b const@{value})"
            f" ({type_} c (if on {value} {value}))"
        )
        assert page.values("a", "b", "c") == [held] * 3


@rule("point-arithmetic")
class TestPointArithmetic:
    @pytest.mark.parametrize(
        ("call", "held"),
        [
            ("(/ p 2)", [1, 3]),
            ("(* p 2)", [4, 12]),
            ("(* 2 p)", [4, 12]),
            ("(+ p q)", [3, 5]),
            ("(- p q)", [1, 7]),
            ("(- p)", [-2, -6]),
            ("(+ (/ p 2) [1 1])", [2, 4]),
            ("(* 0.5 (+ p q))", [1.5, 2.5]),
        ],
    )
    def test_known_and_while_drawing(self, call, held):
        assert live(f"(point p const@[2 6]) (point q const@[1 -1]) (point v {call})")["v"] == held
        page = live(f"(point p [0 0]) (point q [1 -1]) (point v {call})")
        page["p"] = [2, 6]
        assert page["v"] == held


@rule("membership")
class TestMembershipOfNumbers:
    @pytest.mark.parametrize(
        ("value", "int_", "ratio"), [("2.5", False, True), ("2.0", True, True), ("-3", True, True)]
    )
    def test_known_and_while_drawing(self, value, int_, ratio):
        src = "(bool a (is k int)) (bool b (is k ratio)) (bool c (is k real))"
        assert live(f"(real k const@{value}) {src}").values("a", "b", "c") == [int_, ratio, True]
        page = live(f"(real k 0.5) {src}")
        page["k"] = float(value)
        assert page.values("a", "b", "c") == [int_, ratio, True]


@rule("mtpc-exists")
@rule("foreach-bounded-length")
class TestControlsInCopiesThatMayNotExist:
    def test_a_button_acts_only_while_its_copy_exists(self):
        page = live(
            "(int n 2 (>= 0) (<= 4)) (real k 0) (foreach i n (button @'b-{i}' (jump k (+ i 5))))"
        )
        assert [page.exists(f"b-{i}") for i in range(4)] == [True, True, False, False]
        page.press("b-1")
        assert page["k"] == 6
        page.press("b-3")
        assert page["k"] == 6
        page["n"] = 4
        page.press("b-3")
        assert page["k"] == 8


@rule("priorities")
class TestAPriority:
    def test_is_known_when_compiling(self):
        src = "(int p P (>= 1) (<= 9)) (real k 0) (button b (jump k 1) (priority p))"
        live(src.replace("P", "const@7"))
        compile_error(src.replace("P", "7"))


@rule("form-types", "none-for-known-arguments")
class TestTheTypeOfEachPart:
    """A part of an object has the type that its declaration or its signature gives it, however the
    object is reached."""

    OBJECTS = (
        "(point pt [3 4]) (int n 0 (>= 0) (<= 1))"
        " (formula f $'\\term{a}{x}' doc@'d' (real q 7))"
        " (scene s (group g (circle a (r 2)) (circle b (r 3))) (circle c (r 5)))"
    )

    @pytest.mark.parametrize(
        ("part", "type_", "held"),
        [
            ("f.q", "real", 7),
            ("f.doc", "string", "d"),
            ("f.name", "string", "f"),
            ("f.a.opacity", "real", 1),
            ("s[1].r", "real", 5),
            ("s[-1].r", "real", 5),
            ("s[0].r", "list[real]", [2, 3]),
            ("(. (. s 1) 'name')", "string", "c"),
            ("g[n].r", "real", 2),
            ("pt[0]", "real", 3),
            ("pt[-1]", "real", 4),
            ("pt[n]", "real", 3),
            ("(. pt (- 2 1))", "real", 4),
            *(
                (f"((fn ((shape p)) p.{label}) c)", t, v)
                for label, t, v in [
                    ("x", "real", 0),
                    ("pos", "point", [0, 0]),
                    ("shift", "point", [0, 0]),
                    ("opacity", "real", 1),
                    ("rotate", "real", 0),
                    ("name", "string", "c"),
                ]
            ),
        ],
    )
    def test_on_the_page(self, part, type_, held):
        page = live(f"{self.OBJECTS} ({type_} v {part})")
        assert page["v"] == held
        compile_error(f"{self.OBJECTS} (color v {part})")

    @pytest.mark.parametrize("part", ["s[2].r", "g[5].r", "pt[2]", "f.z", "c.points", "pt.z"])
    def test_a_part_that_is_not_there(self, part):
        compile_error(f"{self.OBJECTS} (real v {part})")


@rule("contexts")
class TestAFormWhereAnExpressionIsExpected:
    @pytest.mark.parametrize(
        "form",
        [
            "(circle c)",
            "(scene s)",
            "(canvas cv)",
            "(slider sl k (from 0) (to 1))",
            "(wait 1)",
            "(opt 1)",
            "(m b)",
            "(shaped 1)",
            "(func h () 1)",
            "(record rr (real n 1))",
        ],
    )
    @pytest.mark.parametrize(
        "place", ["(real v X)", "(real v (+ 1 X))", "(real v (f X))", "(real v (if true X 1))"]
    )
    def test_is_an_error(self, form, place):
        compile_error(
            "(real k 1) (motif m () (circle c)) (interface shaped (real r)) (func f ((real x)) x) "
            + place.replace("X", form)
        )
