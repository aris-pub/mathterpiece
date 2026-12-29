import math
from fractions import Fraction

import pytest

from ..live import live
from ..support import compile_error
from ._values import both, drawn, known, number, of_type

rule = pytest.mark.rule

LIMIT = 10**150


def fault(number: int, what: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT values-{number}: {what}")


@rule("number-types", "operators", "same-value-at-both-times")
class TestExactDivision:
    @pytest.mark.parametrize(
        "a, b",
        [(1, -2), (-1, -2), (0, -3), (Fraction(1, 2), Fraction(-2, 3)), (Fraction(1, 2), -3)],
    )
    def test_by_a_negative_number(self, a, b):
        assert drawn("(/ a b)", "ratio|none", a=number(a), b=number(b)) == Fraction(a) / b

    def test_a_negative_int_to_a_negative_odd_power(self):
        k, j = number(-3), number(-1)
        assert drawn("(^ k j)", "ratio|none", k=k, j=j) == Fraction(-1, 3)

    @pytest.mark.parametrize("a", [7, -7, Fraction(-7, 2), Fraction(22, 7), 2**53 + 1, 0])
    @pytest.mark.parametrize("b", [2, 360, Fraction(2, 3), 2**53 + 1])
    def test_by_a_positive_number(self, a, b):
        assert both("(/ a b)", "ratio|none", a=number(a), b=number(b)) == (Fraction(a) / b,) * 2


@rule("number-types", "operators", "same-value-at-both-times")
class TestExactRemainder:
    @pytest.mark.parametrize("a", [7, -7, Fraction(-7, 2), Fraction(22, 7), 2**53 + 1, 0])
    @pytest.mark.parametrize("b", [2, -3, 360, Fraction(-2, 3), 2**53 + 1])
    def test_the_remainder_has_the_sign_of_the_divisor(self, a, b):
        exact = Fraction(a) - b * math.floor(Fraction(a) / b)
        whole = isinstance(a, int) and isinstance(b, int)
        result = "int|none" if whole else "ratio|none"
        assert both("(mod a b)", result, a=number(a), b=number(b)) == (exact, exact)


@rule("exact-numbers-to-reals", "correctly-rounded-reals", "same-value-at-both-times")
class TestPowersOfRatios:
    """No argument is a real, so none is converted, and the power is rounded once."""

    # The cube root of 7 is 1.91293118277238910…, and 7 to the binary64 number nearest to 1/3 is
    # 1.91293118277238896…. The two are nearest to different binary64 numbers.
    CASES = [
        (7, Fraction(1, 3), 1.9129311827723892),
        (Fraction(1, 3), -3, 27.0),
        (Fraction(1, 3), -8, 6561.0),
    ]

    @pytest.mark.parametrize("a, b, exact", CASES)
    def test_known(self, a, b, exact):
        assert known("(^ a b)", "real|none", a=number(a), b=number(b)) == exact

    @pytest.mark.parametrize("a, b, exact", CASES)
    def test_drawn(self, a, b, exact):
        assert drawn("(^ a b)", "real|none", a=number(a), b=number(b)) == exact


@rule("number-result-types", "same-value-at-both-times")
class TestComplexPowers:
    def test_a_large_whole_power(self):
        # (1 + i)^2 is 2i, so (1 + i)^100 is (2i)^50, which is -2^50.
        assert drawn("(^ z n)", "complex|none", z=("complex", "1+1i"), n=("int", "100")) == -(2**50)

    def test_a_large_whole_power_that_is_known(self):
        assert known("(^ z n)", "complex|none", z=("complex", "1+1i"), n=("int", "100")) == -(2**50)

    @pytest.mark.parametrize("z", [1.5 + 0.5j, 0.1 + 0.2j, 3 + 4j, 2 - 3j])
    @pytest.mark.parametrize("n", [0, 1, 2, 5, -1, -7])
    def test_a_small_whole_power(self, z, n):
        re, im = Fraction(1), Fraction(0)
        a, b = Fraction(z.real), Fraction(z.imag)
        for _ in range(abs(n)):
            re, im = re * a - im * b, re * b + im * a
        if n < 0:
            length = re * re + im * im
            re, im = re / length, -im / length
        exact = complex(float(re), float(im))
        sign = "-" if z.imag < 0 else "+"
        z = ("complex", f"{z.real}{sign}{abs(z.imag)}i")
        assert both("(^ z n)", "complex|none", z=z, n=number(n)) == (exact, exact)

    def test_0_to_the_power_0_is_not_none(self):
        # The row for ^ lists 0 to a negative power, and 0 is not negative.
        z, n = ("complex", "0+0i"), ("int", "0")
        assert both("(some? (^ z n))", "bool", z=z, n=n) == (True, True)


@rule("correctly-rounded-reals", "modular-types", "same-value-at-both-times")
class TestAnglesOnThePage:
    """lo + ((v - lo) mod (hi - lo)) is v for a v that lies in the interval already."""

    WRAPS = "the page changes the last digits of a real that it puts into a modular type"

    @pytest.mark.parametrize("v", [0.1, 1e-300, 5.739170477266787])
    def test_a_write_of_a_number_in_the_interval(self, v):
        page = live(f"(angle a 0) (real k {v!r}) (button b (jump a k))")
        page.press("b")
        assert page["a"] == v

    def test_the_inverse_sine_in_degrees(self):
        # asin(0.1) is 5.73917047726678702…°.
        assert drawn("(asind x)", "angle|none", x=("real", "0.1")) == 5.739170477266787

    def test_the_arg_of_a_point(self):
        # atan(2) is 63.4349488229220106…°.
        assert drawn("p.arg", "angle|none", p=("point", "[1 2]")) == 63.43494882292201

    def test_known(self):
        assert known("(asind x)", "angle|none", x=("real", "0.1")) == 5.739170477266787
        assert known("p.arg", "angle|none", p=("point", "[1 2]")) == 63.43494882292201


@rule("rounding", "same-value-at-both-times")
class TestRoundingOfLargeReals:
    """The shortest decimal of the binary64 number 1e23 is 1e23, and its exact value is below."""

    EXACT = int(1e23)

    def test_round_reads_the_shortest_decimal(self):
        assert known("(round x)", "int", x=("real", "1e23")) == 10**23

    def test_round_on_the_page(self):
        assert drawn("(round x)", "int", x=("real", "1e23")) == 10**23

    @pytest.mark.parametrize("f", ["floor", "ceil"])
    def test_floor_and_ceil_on_the_page(self, f):
        assert drawn(f"({f} x)", "int", x=("real", "1e23")) == self.EXACT

    @pytest.mark.parametrize("f", ["floor", "ceil"])
    def test_floor_and_ceil_known(self, f):
        # (floor X) is the largest int at most X, and 10^23 is above X.
        assert known(f"({f} x)", "int", x=("real", "1e23")) == self.EXACT


@rule("same-value-at-both-times")
class TestZeroWithASign:
    """0 and -0 are one number, but fmt writes them as two texts."""

    @pytest.mark.parametrize(
        "expr, x",
        [
            ("(fmt (* x -1))", "0.0"),
            ("(fmt (/ x -3))", "0.0"),
            ("(fmt x)", "-0.0"),
            ("(fmt (places x 0))", "-0.4"),
            ("(fmt (max x 0.0))", "-0.0"),
        ],
    )
    def test_the_text_is_the_same(self, expr, x):
        folded, page = both(expr, "string", x=("real", x))
        assert folded == page


@rule("same-value-at-both-times")
class TestSmallThings:
    def test_a_ratio_beside_a_list_of_reals_in_a_value_of_an_interface(self):
        src = "(interface long (int length)) (var p long {'a' {1 k} 1/2})"
        for form in ("const@", ""):
            assert live(f"(real k {form}2.5) {src}")["p"] == ["a", [1, 2.5], Fraction(1, 2)]

    def test_the_sum_of_an_empty_list_of_complexes(self):
        xs = ("list[complex]", "(as list[complex] {})")
        folded, page = both("(fmt (sum xs))", "string", xs=xs)
        assert folded == page

    def test_steps_at_a_ratio(self):
        # 1/3 is above 0.3333333333333333, so no step is at that time or before it.
        expr = "((steps 1 (at 1/3)) t)"
        assert both(expr, "real", t=("unit", "0.3333333333333333")) == (0, 0)


def record(name: str, a: int) -> str:
    return f"(record {name} (real a {a}))"


@rule("equality-by-content", "identity")
class TestEqualityOfObjects:
    @pytest.mark.parametrize(
        "src",
        [
            record("f", 3) + record("g", 3),
            record("f", 3) + record("g", 4),
            "(palette f (red #'red')) (palette g (red #'blue'))",
        ],
    )
    def test_two_records_are_not_equal(self, src):
        assert live(f"{src} (bool v (= f g))")["v"] is False

    def test_a_record_equals_itself(self):
        assert live(f"{record('f', 3)} (bool v (= f f))")["v"] is True

    def test_two_evaluations_of_rec_are_two_objects(self):
        src = "(func make ((real x)) (rec (real a x))) (bool v (= (make 1) (make 1)))"
        assert live(src)["v"] is False

    @pytest.mark.parametrize(
        "expr", ["(= f g)", "(= (if on f g) g)", "(has? {f} g)", "(= (index {f} g) 0)"]
    )
    def test_two_fonts_with_the_same_parts_are_equal(self, expr):
        src = f"(bool on true) (font f (size 3)) (font g (size 3)) (bool v {expr})"
        assert live(src)["v"] is True

    def test_a_font_whose_size_changes(self):
        page = live(
            "(real k 4 (>= 1)) (font f (size k)) (font g (size 3))"
            "(bool v (= f g)) (bool w (= (font_ (size k)) (font_ (size 3))))"
        )
        assert page.values("v", "w") == [False, False]
        page["k"] = 3
        assert page.values("v", "w") == [True, True]

    OBJECTS = (
        "(real k 0) (bool on true) (movement m k (to 1)) (movement n k (to 1))"
        "(animation go () (jump k 1)) (record f (real a 1)) (record g (real a 1))"
    )

    @pytest.mark.parametrize(
        "x, y, same",
        [
            ("(rec (real a const@1))", "(rec (real a const@1))", False),
            ("(rec (real a k))", "(rec (real a k))", False),
            ("m", "n", False),
            ("m", "m", True),
            ("(if on m n)", "m", True),
            ("(if on m n)", "n", False),
            ("(move k (to 1))", "(move k (to 1))", False),
            ("(go)", "(go)", False),
            ("(if on f g)", "f", True),
            ("(if on f g)", "g", False),
        ],
    )
    def test_an_object_is_equal_to_itself_alone(self, x, y, same):
        page = live(f"{self.OBJECTS} (bool v (= {x} {y})) (bool w (!= {x} {y}))")
        assert page.values("v", "w") == [same, not same]

    @pytest.mark.parametrize("made", ["(move k (to 1) (duration 2))", "(rec (real a k))"])
    def test_an_object_that_a_let_names_is_one_object(self, made):
        assert live(f"{self.OBJECTS} (bool v (let ((q {made})) (= q q)))")["v"] is True

    def test_the_items_of_a_list_of_records(self):
        page = live(
            f"{self.OBJECTS} (list[record] l {{f g}}) (bool v (= l[0] l[1])) (bool w (= l[0] f))"
        )
        assert page.values("v", "w") == [False, True]

    def test_two_fonts_of_different_sizes_are_not_equal(self):
        assert live("(font f (size 3)) (font g (size 4)) (bool v (= f g))")["v"] is False


@rule("equality-by-content", "list-reading")
class TestEqualityInsideAList:
    @pytest.mark.parametrize("x", [Fraction(1, 3), 2**53 + 1, 10**150])
    def test_an_item_that_is_there(self, x):
        listed = (f"list[{of_type(x)}]", f"{{7 {number(x)[1]}}}")
        assert drawn("(has? xs x)", "bool", xs=listed, x=number(x)) is True
        assert drawn("(index xs x)", "int|none", xs=listed, x=number(x)) == 1

    def test_an_item_that_is_not_there(self):
        inputs = {"xs": ("list[int]", f"{{{2**53}}}"), "x": number(2**53 + 1)}
        assert drawn("(has? xs x)", "bool", **inputs) is False

    @pytest.mark.parametrize("x", [Fraction(1, 3), 2**53 + 1, 0.5])
    def test_equal_lists(self, x):
        assert both("(= {x 7} {y 7})", "bool", x=number(x), y=number(x)) == (True, True)


@rule("operators", "same-value-at-both-times")
class TestOrder:
    """Only an arithmetic function and = convert a ratio to a real. The binary64 number nearest
    to 1/3 is below 1/3."""

    CASES = [
        (">", Fraction(1, 3), 0.3333333333333333),
        (">", 2**53 + 1, 9007199254740992.0),
        ("<", 1e150, LIMIT),
    ]

    @pytest.mark.parametrize("op, a, b", CASES)
    def test_known(self, op, a, b):
        assert known(f"({op} a b)", "bool", a=number(a), b=number(b)) is True

    @pytest.mark.parametrize("op, a, b", CASES)
    def test_drawn(self, op, a, b):
        assert drawn(f"({op} a b)", "bool", a=number(a), b=number(b)) is True


@rule("none-for-known-arguments")
class TestKnownArgumentsForNone:
    @pytest.mark.parametrize(
        "src",
        [
            "(int|none v (first {1 2} (fn x (> x 5))))",
            "(int|none v (index {1 2} 3))",
            "(int v (or? (index {1 2} 3) 7))",
            "(point|none v (/ [1 2] 0))",
            "(complex|none v (/ 1i 0))",
            "(complex|none v (^ 0i -1))",
            "(real|none v (/ 1 0))",
            "(list[real]|none v (lerp {0 1} {1} 0.5))",
            "(int|none v (first (as list[int] {}) (fn x true)))",
            "(real|none v (min (as list[real] {})))",
            "(angle|none v (let ((p [0 0])) p.arg))",
        ],
    )
    def test_is_refused(self, src):
        compile_error(src)

    @pytest.mark.parametrize(
        "src",
        [
            "(list[int] xs {1 2}) (int|none v (index xs 3))",
            "(func f ((real x)) (/ 1 x)) (list[real|none] v (map {(f 0)} (fn x x)))",
            "(func f ((int x)) (or? (index {1 2} x) 7)) (int v (f 3))",
        ],
    )
    def test_is_accepted_where_an_argument_is_not_known(self, src):
        assert live(src)["v"] in (None, [None], 7)


@rule("no-none-in-combined-lists")
class TestSortedWithNone:
    @pytest.mark.parametrize("xs", ["xs", "{1 none -2}"])
    def test_a_function_that_takes_none(self, xs):
        listed = "(list[real|none] xs {1 none -2})"
        f = "(fn (((real|none) x)) (or? x 0))"
        page = live(f"{listed} (list[real|none] v (sorted {xs} {f}))")
        assert page["v"] == [-2, None, 1]


MASK = 2**32 - 1


def hashed(*numbers: int) -> int:
    """h of rule random-hash, step by step."""
    h = 0x811C9DC5
    for x in numbers:
        h = ((h ^ (x & MASK)) * 0x01000193) & MASK
        h ^= h >> 15
        h = (h * 0x2C1B3C6D) & MASK
        h ^= h >> 12
        h = (h * 0x297A2D39) & MASK
        h ^= h >> 15
    return h


def u(seed: int, site: int, k: int = 0) -> Fraction:
    return Fraction(hashed(seed, site, k), 2**32)


NAMES = "(import rand rand rand-int choice shuffled next-seed dice-roll)"


def site_of(src: str, name: str) -> int | None:
    """The site of the call (rand) whose value a container holds, with the seed 1."""
    value = live(f"{NAMES} (rand-seed seeded 1) {src}")[name]
    return next((p for p in range(20) if float(u(1, p)) == value), None)


@rule("random-values", "random-hash")
class TestRandomValues:
    @pytest.mark.parametrize("seed", [0, 7, -1, 2**32 + 7, -(2**40)])
    def test_each_function_before_and_after_a_roll(self, seed):
        page = live(
            f"{NAMES} (rand-seed s {seed}) (real a (rand)) (real b (rand -2 3)) "
            "(int c (rand-int -3 9)) (string d (choice {'a' 'b' 'c'})) "
            "(list[int] e (shuffled {0 1 2 3 4 5 6 7 8 9})) (button r (dice-roll s))"
        )
        for _ in range(2):
            order = list(range(10))
            for i in range(9, 0, -1):
                j = math.floor(u(seed, 4, i) * (i + 1))
                order[i], order[j] = order[j], order[i]
            assert page.values("s", "a", "b", "c", "d", "e") == [
                seed,
                float(u(seed, 0)),
                float(-2 + u(seed, 1) * 5),
                -3 + math.floor(u(seed, 2) * 13),
                "abc"[math.floor(u(seed, 3) * 3)],
                order,
            ]
            page.press("r")
            seed = hashed(seed, 0x9E3779B9)

    def test_the_next_value_of_a_large_seed(self):
        seed = 2**53 + 1
        page = live(f"{NAMES} (rand-seed s {seed}) (int n (next-seed s))")
        assert page["n"] == hashed(seed, 0x9E3779B9)

    def test_a_rand_int_between_ends_far_apart(self):
        page = live(f"{NAMES} (rand-seed s 7) (int n (rand-int 0 {10**24}))")
        assert page["n"] == math.floor(u(7, 0) * (10**24 + 1))


@rule("random-site")
class TestSites:
    def test_the_example_with_a_foreach_and_a_motif(self):
        page = live(
            "(import rand rand) (rand-seed seeded 5)"
            "(motif dot ((real k 0)) (circle c (r (rand 1 2))))"
            "(scene s"
            "  (circle c (r (rand 1 2)) (x (rand (rand 0 1) 5)))"
            "  (foreach i 2 (circle @'q-{i}' (r (rand 0 1))))"
            "  (dot d (k (rand 0 1))))"
        )
        inner = Fraction(float(u(5, 2)))
        assert page.values("c.r", "c.x", "q-0.r", "q-1.r", "d.k", "d.c.r") == [
            float(1 + u(5, 0)),
            float(inner + u(5, 1) * (5 - inner)),
            float(u(5, 3)),
            float(u(5, 4)),
            float(u(5, 5)),
            float(1 + u(5, 6)),
        ]

    @pytest.mark.parametrize(
        "first, site",
        [
            ("(real z 0) (button b (jump z (rand)))", 1),
            (
                "(real z 0) (animation go () (move z (to (rand)))) (button b (go)) (button c (go))",
                2,
            ),
            ("(motif m () (circle c (r (rand))))", 0),
            ("(let ((q (rand))) (real a q) (real b q))", 1),
            ("(int n 1 (>= 0) (<= 3)) (foreach i n (real @'w-{i}' (rand)))", 3),
            ("(scene s (circle a (r (rand))) (circle b (like a)))", 2),
        ],
    )
    def test_the_site_after_other_calls(self, first, site):
        assert site_of(f"{first} (real v (rand))", "v") == site

    @pytest.mark.parametrize(
        "first",
        [
            "(real a (if true 1 (rand)))",
            "(real a (cond (true 1) (else (rand))))",
            "(bool a (and false (> (rand) 0.5)))",
            "(real a (or? 5 (rand)))",
            "(string a (type-of (rand)))",
            "(real a (let ((x (rand)) (y 1)) y))",
        ],
    )
    def test_a_call_that_is_not_evaluated_has_a_site(self, first):
        assert site_of(f"{first} (real v (rand))", "v") == 1

    def test_each_copy_of_a_foreach_has_the_site(self):
        src = "(foreach i 2 (real @'w-{i}' (if (= i 0) (rand) 5))) (real v (rand))"
        assert site_of(src, "v") == 2

    @pytest.mark.parametrize(
        "src, names",
        [
            ("(scene s (circle a (x (rand)) (r (rand))))", ["a.x", "a.r"]),
            (
                "(scene s (circle a (r (rand))) (circle b (like a) (x (rand))))",
                ["a.r", "b.x", "b.r"],
            ),
            (
                r"(formula f $'\term{a}{x}' (real w (rand)) (term a (opacity (rand))))",
                ["f.w", "f.a.opacity"],
            ),
            (
                "(motif m ((real k 1)) (foreach i 2 (circle @'c-{i}' (r (rand)))))"
                "(scene s (foreach j 2 (m @'a-{j}' (k (rand)))))",
                ["a-0.k", "a-0.c-0.r", "a-0.c-1.r", "a-1.k", "a-1.c-0.r", "a-1.c-1.r"],
            ),
        ],
    )
    def test_the_order_of_the_source(self, src, names):
        assert [site_of(src, name) for name in names] == list(range(len(names)))

    def test_the_condition_of_an_exists_when_is_in_its_place(self):
        src = (
            "(scene s (circle|none a (r (rand))) (circle b (r (rand)))"
            " (exists-when a (> (rand) 0.0))) (real v (rand))"
        )
        assert [site_of(src, name) for name in ("a.r", "b.r", "v")] == [0, 1, 3]

    def test_the_calls_of_an_imported_file_are_in_the_place_of_the_import(self, tmp_path):
        text = "(import rand rand) (real p const@(rand)) (motif m () (circle c (r (rand))))"
        (tmp_path / "file.mtp").write_text(text)
        page = live(
            "(import rand rand) (rand-seed s 1) (real a (rand)) (import file) (real b (rand))"
            "(scene d (file.m k))",
            tmp_path / "main.mtp",
        )
        # The calls of the file use the seed of the file rand, which starts at 0.
        assert page.values("a", "b", "k.c.r") == [float(u(1, 0)), float(u(1, 2)), float(u(0, 3))]

    def test_a_pos_before_a_radius(self):
        src = "(scene s (circle a (pos [(rand) (rand)]) (r (rand))))"
        assert [site_of(src, name) for name in ("a.x", "a.y", "a.r")] == [0, 1, 2]


@rule("colormap-colors")
class TestColormaps:
    MAP = "(colormap m {#'blue' #'white' #'red' #'lime' #'black'} (positions {0 0.5 0.5 0.5 1}))"

    @pytest.mark.parametrize(
        "x, channels",
        [
            (-1, (0, 0, 1)),
            (0, (0, 0, 1)),
            (0.25, (0.5, 0.5, 1)),
            # The last of the three colors at 0.5.
            (0.5, (0, 1, 0)),
            (0.75, (0, 0.5, 0)),
            (2, (0, 0, 0)),
        ],
    )
    def test_three_colors_at_one_position(self, x, channels):
        # The lime of CSS is #00ff00.
        for i, channel in enumerate("rgb"):
            read = f"(let ((c (m x))) c.{channel})"
            assert both(read, "real", self.MAP, x=("real", x)) == (channels[i],) * 2

    def test_a_clear_color_at_an_end_keeps_its_channels(self):
        before = "(colormap m {#'ff000000' #'blue'})"
        assert both("(m x)", "color", before, x=("real", "-1")) == ("#ff000000",) * 2


@rule("point-reads", "correctly-rounded-reals")
class TestPointsThroughFrames:
    GROUP = (
        "(group g (shift [5 1]) (rotate 90) (scale-x 2)"
        " (circle p (pos [1 3])) (line m (from [1 0]) (to [0 1])) (circle q (pos o.pos)))"
    )

    @pytest.mark.parametrize(
        "read, at",
        [
            ("g.p.pos", [2, 3]),
            ("[g.p.x g.p.y]", [2, 3]),
            ("[g.m.from.x g.m.to[1]]", [5, 1]),
            ("(let ((s g.p)) s.pos)", [2, 3]),
        ],
    )
    def test_out_of_a_group(self, read, at):
        page = live(f"(scene s (circle o) {self.GROUP}) (point v {read})")
        assert page["v"] == at

    def test_into_a_group(self):
        # q is drawn where o is, so its own coordinates are ((3 - 1) / 2, -(2 - 5)).
        page = live(f"(scene s (circle o (pos [2 3])) {self.GROUP})")
        assert page.values("q.x", "q.y") == [1, 3]

    def test_a_variable_that_holds_a_point_is_in_the_scene(self):
        src = "(point q [2 3]) (scene s (group g (shift [5 1]) (circle d (pos q))))"
        assert live(f"{src} (point v g.d.pos)")["v"] == [2, 3]

    def test_two_turns_of_45_degrees_are_one_of_90(self):
        page = live(
            "(scene s (group g (rotate 45) (group h (rotate 45) (circle c (x 1)))))"
            "(point v g.h.c.pos)"
        )
        assert page["v"] == [0, 1]


DOWN = "(func[int] down ((int m)) (if (<= m 0) 0 (+ 1 (down (- m 1)))))"


@rule("call-depth-limit", "call-depth-proof")
class TestDepthThroughBuiltInFunctions:
    """A function that is passed to map is a call of its own, one deep."""

    def test_known(self):
        assert live(f"{DOWN} (list[int] v (map {{254}} (fn k (down k))))")["v"] == [254]
        compile_error(f"{DOWN} (list[int] v (map {{255}} (fn k (down k))))")

    def test_drawn(self):
        page = live(f"{DOWN} (int n 1 (>= 0) (<= 254)) (list[int] v (map {{n}} (fn k (down k))))")
        page["n"] = 254
        assert page["v"] == [254]
        compile_error(f"{DOWN} (int n 1 (>= 0) (<= 255)) (list[int] v (map {{n}} (fn k (down k))))")


@rule("range-rules", "form-types")
@fault(48, "the range of a power is narrower than the rule states")
def test_the_range_of_a_power_of_an_int_that_may_be_negative():
    # The lower end of k is below 0 and j is not known, so the range is the whole number limit.
    compile_error(
        "(int k 3 (>= -3) (<= 3)) (int j 3 (>= 2) (<= 3)) (int v (^ k j) (>= -30) (<= 30))"
    )


@rule("light-and-dark-values", "color-channels")
class TestLightAndDarkOnThePage:
    COLORS = "(color a (light-dark #'red' #'blue')) (color b (light-dark #'lime' #'white'))"

    def test_a_channel_is_read_from_the_light_value(self):
        page = live(f"{self.COLORS} (list[real] v {{a.r a.g a.b b.r b.g}})")
        assert page["v"] == [1, 0, 0, 0, 1]

    @pytest.mark.parametrize("i, light, dark", [(0, 0.5, 0.5), (1, 0.5, 0.5), (2, 0, 1)])
    def test_each_value_is_mixed_with_the_value_of_the_same_page(self, i, light, dark):
        page = live(f"{self.COLORS} (color v (mix a b 0.5))")
        both_values = page["v"].removeprefix("light-dark(").removesuffix(")").split("), ")
        channels = [float(value.replace("color(srgb ", "").split()[i]) for value in both_values]
        assert channels == [light, dark]


@rule("colormaps")
def test_a_color_of_a_colormap_that_a_writer_changes():
    page = live("(color c #'red') (colormap m {c #'blue'}) (color v (m 0))")
    page["c"] = "#00ff00ff"
    assert page["v"] == "#00ff00ff"


@rule("colormaps")
class TestTheArgumentsOfAColormap:
    @pytest.mark.parametrize(
        "colors",
        [
            "((list[color] (length 2)) c {#'red' #'blue'})",
            "(color k #'red') (list[color] c {k #'blue'})",
        ],
    )
    def test_colors_of_a_known_length_that_are_not_known(self, colors):
        assert live(f"{colors} (colormap m c) (color v (m 0))")["v"] == "#ff0000ff"

    def test_positions_of_none(self):
        page = live("(colormap m {#'red' #'blue'} (positions none)) (color v (m 1))")
        assert page["v"] == "#0000ffff"
        page = live("(colormap m {#'red'} (positions none) (doc 'one color')) (color v (m 1))")
        assert page["v"] == "#ff0000ff"

    def test_one_position_for_each_color_that_is_not_known(self):
        colors = "(color k #'red') (list[color] c {k #'blue'})"
        compile_error(f"{colors} (colormap m c (positions {{0}}))")
        page = live(f"{colors} (colormap m c (positions {{0 4}})) (color v (m 3))")
        page["k"] = "#0000ffff"
        assert page["v"] == "#0000ffff"


FREE = "(ratio r 1/3) (int n 9007199254740993) (string k 'a') (color c #'red') "
CONST = (
    "(ratio r const@1/3) (int n const@9007199254740993) (string k const@'a')(color c const@#'red') "
)


def in_a_union(src: str, name: str) -> list:
    """The value of a name with const inputs, then with free ones that the page reads."""
    return [live(inputs + src)[name] for inputs in (CONST, FREE)]


@rule("same-value-at-both-times", "number-types")
class TestNumbersInAUnion:
    @pytest.mark.parametrize(
        "src, value",
        [
            ("(ratio|string v r)", Fraction(1, 3)),
            ("(int|string v n)", 2**53 + 1),
            ("(ratio|point v (if (> r 0) r [0 1]))", Fraction(1, 3)),
            ("(ratio|none q none) (ratio|string v (or? q r))", Fraction(1, 3)),
            ("(func f ((ratio|string q)) q) (ratio|string v (f r))", Fraction(1, 3)),
            ("(list[ratio|string] v {r 'a'})", [Fraction(1, 3), "a"]),
            ("(list[ratio]|string v {r n})", [Fraction(1, 3), 2**53 + 1]),
            ("(real|string v r)", 1 / 3),
            ("(complex|string v r)", complex(1 / 3)),
            ("(list[real|string] v {r 1 'a'})", [1 / 3, 1, "a"]),
            ("(list[ratio|string] q {r 'a'}) (list[real|string] v q)", [1 / 3, "a"]),
            ("(point|list[ratio] q {r 1}) (point|list[real] v q)", [1 / 3, 1]),
            ("(ratio|string q r) (string v f'{q}')", "1/3"),
            ("(real|string q r) (string v f'{q}')", "0.3333333333333333"),
            ("(complex|string q r) (string v f'{q}')", "0.3333333333333333+0.0i"),
            ("(list[real|string] q {1 r 'a'}) (string v f'{q}')", "{1.0 0.3333333333333333 a}"),
        ],
    )
    def test_is_held_as_the_type_holds_it(self, src, value):
        for got in in_a_union(src, "v"):
            assert (got, type(got)) == (value, type(value))

    def test_a_write(self):
        page = live(f"{FREE} (ratio|string v 'a') (button b (jump v r))")
        page.press("b")
        assert page["v"] == Fraction(1, 3)


@rule("equality-by-content", "list-reading", "same-value-at-both-times")
class TestEqualityWithAUnion:
    @pytest.mark.parametrize(
        "expr, value",
        [
            ("(= q 1/3)", True),
            ("(= q r)", True),
            ("(has? {r 'a'} r)", True),
            ("(has? {k r} q)", True),
            ("(has? {k c} k)", True),
            ("(has? {k c} 'red')", False),
            ("(index {k c} c)", 1),
            ("(index {k [0 1]} [0 1])", 1),
            ("(has? {p} {r 1})", True),
            ("(has? {{r 1}} p)", True),
        ],
    )
    def test_an_item_of_the_same_kind(self, expr, value):
        src = f"(ratio|string q r) (list[ratio]|string p {{r 1}}) (bool|int|none v {expr})"
        assert in_a_union(src, "v") == [value, value]


@rule("equality-by-content")
@pytest.mark.parametrize("other", ["#ff0000", "#f00", "RED"])
def test_two_strings_that_name_one_color_are_not_equal(other):
    for form in ("const@", ""):
        page = live(f"(string k {form}'red') (bool v (= k '{other}')) (bool w (has? {{k}} k))")
        assert page.values("v", "w") == [False, True]


@rule("list-functions", "min-and-max", "same-value-at-both-times")
class TestListsOfAUnion:
    """The items of xs are strings and colors, whose kinds a function tells apart."""

    XS = "(list[string|color] xs {k c}) (list[string] ys {k 'bc'}) "

    @pytest.mark.parametrize(
        "decl, value",
        [
            ("(string|color|none v (first xs (fn q (is q color))))", "#ff0000ff"),
            ("(string|color|none v (max xs (key (fn q (if (is q string) 1 0)))))", "a"),
            ("(list[string|color] v (sorted xs (fn q (if (is q color) 0 1))))", ["#ff0000ff", "a"]),
            (
                "(list[bool] v (map (repeated k 2) (fn ((string|color q)) (is q color))))",
                [False] * 2,
            ),
            ("(list[bool] v (map ys (fn ((string|color q)) (is q string))))", [True, True]),
            ("(int v (count ys (fn ((string|color q)) (is q string))))", 2),
            (
                "(list[bool] v (map (flattened {xs ys}) (fn q (is q color))))",
                [False, True, False, False],
            ),
            (
                "(string|color|none q (first ys (fn ((string|color x)) (is x string))))"
                "(bool v (is q string))",
                True,
            ),
        ],
    )
    def test_each_item_keeps_its_kind(self, decl, value):
        assert in_a_union(self.XS + decl, "v") == [value, value]
