"""Tests of docs/spec/well-formedness.md, written from the spec alone."""

import math
from fractions import Fraction

import pytest

from ..live import live
from ..support import compile_error

rule = pytest.mark.rule

LIMIT = 10**150


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


def after(src: str, movement: str):
    """The page of a source after one press of a button with the movement."""
    page = live(f"{src} (button press {movement})")
    page.press("press")
    return page


def lit(x) -> str:
    return f"{x.numerator}/{x.denominator}" if isinstance(x, Fraction) else repr(x)


def probe(decls: str, x: str, t: str, condition: str) -> str:
    """A source that compiles only when the prover counts x as meeting the condition."""
    return f"(func probe ((({t} {condition}) x)) x) {decls} ({t}|none v (probe {x}))"


def range_is(decls: str, x: str, lo, hi, t: str) -> None:
    live(probe(decls, x, t, f"(>= {lit(lo)}) (<= {lit(hi)})"))
    compile_error(probe(decls, x, t, f"(> {lit(lo)})"))
    compile_error(probe(decls, x, t, f"(< {lit(hi)})"))


N = "(int n 1 (>= -3) (<= 2)) "
P = "(int p 2 (>= 1) (<= 4)) "
Q = "(ratio q 1/2 (>= -1/2) (<= 3/2)) "
K = "(real k 1 (>= -3) (<= 2)) "


@rule("range-rules", "constraint-proof")
class TestRanges:
    @pytest.mark.parametrize(
        "decls, x, lo, hi, t",
        [
            (N + P, "(/ n p)", Fraction(-3), Fraction(2), "ratio"),
            (N + "(int m -2 (>= -4) (<= -1))", "(mod n m)", -4, 0, "int"),
            (N + "(int m 2 (>= 0) (<= 4))", "(mod n m)", 0, 4, "int"),
            (N, "(mod n 1)", 0, 0, "int"),
            (Q, "(mod q 1)", Fraction(0), Fraction(1), "ratio"),
            (Q, "(/ 1 q)", -LIMIT, LIMIT, "ratio"),
            (P + "(int e 1 (>= -1) (<= 3))", "(^ p e)", Fraction(1, 4), Fraction(64), "ratio"),
            (P, "(^ 1/2 p)", 1 / 16, 1 / 2, "real"),
            ("(int o 2 (one-of 2 5))", "(+ o 0)", -LIMIT, LIMIT, "int"),
            ("(int o 2 (>= 1.5) (< 4.5))", "(+ o 0)", 2, 4, "int"),
            ("(int o 2 (>= 0) (>= 1) (<= 7) (< 6))", "(+ o 0)", 1, 5, "int"),
            ("(real o 2 (>= 0) (> 0))", "(+ o 0)", 5e-324, 1e150, "real"),
            ("((modular int 2 5) a 2)", "(unwrap a)", 2, 5, "int"),
            (K, "(let ((a (* 2 k)) (b (+ a 1))) (- b))", -5, 5, "real"),
            (K + "(record r (real x (* 2 k)))", "r.x", -6, 4, "real"),
            (K + "(real b free@k)", "b", -1e150, 1e150, "real"),
            (K + "(list l {{k 5} {7 8}})", "l[1][0]", -3, 8, "real"),
            (K, "(if (> k 1) (if (< k 0) 100 2) 2)", 2, 2, "real"),
            (K, "(cond ((> k 1) 0) ((> k 0) k) (else 0))", 0, 1, "real"),
            (K, "(let ((j (* 2 k))) (if (> k 1) j 3))", -6, 4, "real"),
            (K, "(if (is k (real (>= 1))) 0 k)", -3, math.nextafter(1, 0), "real"),
            (K, "(if (is k (real (>= 0) (<= 1))) 0 k)", -3, 2, "real"),
            (N, "(if (> n -1/2) n 1)", 0, 2, "int"),
        ],
    )
    def test_the_range(self, decls, x, lo, hi, t):
        range_is(decls, x, lo, hi, t)

    @pytest.mark.parametrize("x, t", [("(/ 1 n)", "ratio"), ("(/ 5 n)", "ratio")])
    def test_a_division_by_an_int_that_may_be_0(self, x, t):
        compile_error(probe(N, x, t, "(<= 5)"))

    def test_a_power_with_a_base_below_0(self):
        compile_error(probe(N + "(int e 1 (>= 1) (<= 3))", "(^ n e)", "int", "(<= 27)"))

    def test_the_whole_number_limit_of_a_ratio(self):
        decls = "(int n 1) (int e 1 (>= -1) (<= 3))"
        compile_error(probe(decls, "(^ n e)", "ratio", f"(> {-LIMIT}) (< {LIMIT})"))

    @pytest.mark.parametrize(
        "x",
        [
            "(map (range 0 4) (fn i xs[i]))",
            "(map (range 0 xs.length) (fn ((int i)) xs[i]))",
            "(collect ((x i xs)) (+ x (* 0 i)))",
        ],
    )
    def test_the_items_of_a_known_range(self, x):
        assert live(f"(list[real] xs const@{{5 6 7 8}}) (list[real] v {x})")["v"] == [5, 6, 7, 8]

    def test_the_items_of_a_known_list(self):
        src = "(list[real] xs const@{5 6 7 8}) (list[real] v (map {0 3} (fn i xs[i])))"
        assert live(src)["v"] == [5, 8]


@rule("may-evaluate-to-none", "none-without-ranges")
class TestAnIndexThatMayBeNone:
    LIST = "(list[real] xs {1 2} (length 2)) (int|none k 1 (>= 0) (<= 1)) "
    GROUP = "(scene s (group g (circle a (r 1)) (circle b (r 2)))) "

    @pytest.mark.parametrize(
        "src",
        [
            LIST + "(real a xs[k])",
            GROUP + "(int|none k 1 (>= 0) (<= 1)) (let ((w g[k])) (real v w.r))",
            GROUP + "(string|none k 'a' (one-of 'a' 'b')) (let ((w g[k])) (real v w.r))",
        ],
    )
    def test_the_type_includes_none(self, src):
        compile_error(src)

    def test_the_item_is_none(self):
        assert after(self.LIST + "(real|none a xs[k])", "(jump k none)")["a"] is None


@rule("no-dependency-cycles")
class TestCycles:
    @pytest.mark.parametrize(
        "whens",
        [
            "(exists-when a (some? b)) (exists-when b (some? a))",
            "(exists-when a (none? b)) (exists-when b (some? a))",
        ],
    )
    def test_two_shapes_that_exist_when_the_other_does(self, whens):
        compile_error(f"(scene s (circle|none a) (circle|none b) {whens})")

    def test_a_shape_whose_existence_reads_an_attribute_of_the_other(self):
        compile_error(
            "(scene s (circle|none c) (rect|none w)"
            " (exists-when c (> (or? w.width 0) 0)) (exists-when w (some? c)))"
        )

    def test_a_chain_with_no_cycle(self):
        src = "(real k 1) (scene s (circle|none c) (circle|none d (r c.r)) (exists-when c (> k 0)))"
        assert live(src).exists("d")
        assert not after(src, "(jump k -1)").exists("d")


@rule("self-reference")
class TestSelfReference:
    @pytest.mark.parametrize("x", ["(* 3 g[0].r)", "(* 3 g.a.r)", "(* 3 g.members.length 0.5)"])
    def test_a_member_reads_another_one_by_a_known_index(self, x):
        assert live(f"(scene s (group g (circle a (r 1)) (circle b (r {x}))))")["b.r"] == 3

    def test_a_member_chosen_from_the_members(self):
        src = "(scene s (group g (circle a (r 1)) (circle b (r (* 3 g.members[0].r)))))"
        assert live(src)["b.r"] == 3

    @pytest.mark.parametrize(
        "argument",
        ["(defaults (stroke-width g.members.length))", "(clip (rect_ (width g.members.length)))"],
    )
    def test_the_defaults_and_the_clip_read_the_number_of_members(self, argument):
        assert live(f"(scene s (group g {argument} (circle a (r 3)) (circle b)))")["a.r"] == 3

    @pytest.mark.parametrize(
        "src, name",
        [
            ("(motif d ((real z 1)) (circle c)) (scene s (d q (z 4) (rotate q.z)))", "q.rotate"),
            ("(motif d ((real z) (real w)) (circle c)) (scene s (d q (z 4) (w q.z)))", "q.w"),
            ("(variant v ((nonneg p 1)) (rect_ (width p))) (scene s (v q (p 4) (x q.p)))", "q.x"),
        ],
    )
    def test_a_shape_of_a_motif_reads_its_own_attribute(self, src, name):
        assert live(src)[name] == 4

    def test_a_circle_reads_its_own_attribute(self):
        assert live("(scene s (circle c (r 2) (stroke-width (* 2 c.r))))")["c.stroke-width"] == 4


@rule("writable-targets")
class TestTargets:
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c)) (button b (jump c.name 'x'))",
            "(record r (real a 1)) (button b (jump r.name 'x'))",
            "(string s 'ab') (button b (jump s.length 2))",
            "(list[int] l {1}) (button b (jump l.length 2))",
        ],
    )
    @fault(17, "a name and a length are accepted as targets, and no free container holds them")
    def test_a_name_and_a_length_are_no_targets(self, src):
        compile_error(src)

    SHAPES = "(scene s (circle c (r 4)) (circle d (r 5))) "

    @pytest.mark.parametrize(
        "decl, target",
        [
            ("(var v circle c)", "v.r"),
            ("(var v circle c)", "v.pos.x"),
            ("(list[circle] v {c d})", "v[0].r"),
            ("(record q (var v circle c))", "q.v.r"),
            ("(record q (real a 1)) (interface has (real a)) (var v has q)", "v.a"),
        ],
    )
    def test_an_attribute_of_the_object_that_a_free_variable_holds(self, decl, target):
        compile_error(f"{self.SHAPES} {decl} (button b (jump {target} 3))")

    def test_an_attribute_of_the_object_that_a_const_variable_holds(self):
        page = after(self.SHAPES + "(var v circle const@c)", "(at-once (jump v.r 3) (jump v.x 1))")
        assert page.values("c.r", "c.x", "d.r") == [3, 1, 5]

    @pytest.mark.parametrize(
        "decls, movement, name, held",
        [
            ("(list[list[real]] xs {{1 2} {3}})", "(jump xs[0][1] 7)", "xs", [[1, 7], [3]]),
            ("(list[point] xs {[1 2] [3 4]})", "(jump xs[1].y 7)", "xs", [[1, 2], [3, 7]]),
            ("(point p [3 4])", "(jump p.mod 10)", "p", [6, 8]),
            ("(color c #'red')", "(jump c.g 1)", "c", "#ffff00ff"),
            ("(record r (record q (real a 1)))", "(jump r.q.a 7)", "r.q.a", 7),
        ],
    )
    def test_a_part_of_a_part(self, decls, movement, name, held):
        assert after(decls, movement)[name] == held


@rule("writer-guards")
class TestGuards:
    def test_a_limit_that_reads_the_target_through_a_let(self):
        compile_error("(real k 1) (let ((q k)) (button b (jump k 9) (<= k (* 2 q))))")

    @pytest.mark.parametrize(
        "src",
        [
            "(let ((q k)) (let ((r (+ q 1))) (button b (jump k 9) (<= k r))))",
            "(real n k) (let ((q n)) (button b (jump k 9) (<= k q)))",
            "(scene s (circle c)) (let ((q c)) (button b (jump c.r 9) (<= c.r q.r)))",
        ],
    )
    def test_a_limit_that_reads_it_through_two_names(self, src):
        compile_error("(real k 1) " + src)

    def test_a_limit_that_reads_another_container_through_a_let(self):
        src = "(real k 1) (real m 5) (let ((q m)) (button b (jump k 9) (<= k q)))"
        page = live(src)
        page.press("b")
        assert page["k"] == 5

    def test_a_limit_that_reads_the_target_through_a_function(self):
        compile_error("(real k 1) (func f () k) (button b (jump k 9) (<= k (f)))")

    def test_the_x_and_the_y_of_the_position_that_is_dragged(self):
        page = live(
            "(scene s (circle c)) (canvas v s (on-drag c c.pos (<= c.pos.x 5) (>= c.pos[1] -1)))"
        )
        page.pointer("c", "down", 0, 0)
        page.pointer("c", "move", 9, 9)
        assert page.values("c.x", "c.y") == [5, -1]


@rule("written-values")
class TestWrittenValues:
    @pytest.mark.parametrize(
        "movement",
        [
            "(in-order (foreach i 5 (jump k i)))",
            "(let ((q (f 1))) (jump k q))",
            "(if on (jump k 5) (jump k 1))",
        ],
    )
    def test_a_known_value_that_breaks_the_conditions(self, movement):
        compile_error(
            "(real k 1 (<= 2)) (bool on true) (func f ((real x)) (* 5 x))"
            f" (button b (in-order {movement}))"
        )


@rule("unproved-conditions")
class TestABoundVariableThatBreaksItsConditions:
    MOTIF = "a variable in the body of a motif holds a value that breaks its conditions"

    @pytest.mark.parametrize(
        "src, name",
        [
            ("(record r (record u (nonneg|none q a)))", "r.u.q"),
            ("(formula f $'x' (nonneg|none q a))", "f.q"),
            ("(foreach i 2 (nonneg|none @'q-{i}' (- a i)))", "q-0"),
        ],
    )
    def test_it_is_none(self, src, name):
        assert after(f"(real a 1) {src}", "(jump a -1)")[name] is None

    @pytest.mark.parametrize(
        "motif, use",
        [
            ("(motif m () (nonneg|none q a) (circle c (r (or? q 3))))", "(m b)"),
            ("(motif m ((real p)) (nonneg|none q p) (circle c (r (or? q 3))))", "(m b (p a))"),
        ],
    )
    def test_it_is_none_in_the_body_of_a_motif(self, motif, use):
        page = after(f"(real a 1) {motif} (scene s {use})", "(jump a -1)")
        assert page.values("b.q", "b.c.r") == [None, 3]

    def test_a_known_value_in_a_copy_of_the_body(self):
        src = "(motif m ((real p 0)) (nonneg|none q (- p 5)) (circle c (r 1))) (scene s (m b))"
        assert live(src)["b.q"] is None


@rule("self-reference")
class TestReadsOfTheMembers:
    def test_the_first_member_reads_the_number_of_all_of_them(self):
        src = "(scene s (group g (circle a (r (* 2 g.members.length))) (circle b) (circle c)))"
        assert live(src)["a.r"] == 6

    def test_an_index_counts_back_from_the_last_member(self):
        src = "(scene s (group g (circle a (r 5)) (circle b (r g.members[-3].r)) (circle c)))"
        assert live(src)["b.r"] == 5

    @pytest.mark.parametrize(
        "body",
        [
            "(circle a (r g.members[1].r)) (circle b)",
            "(circle a) (circle b (r g.members[1].r))",
            "(circle a) (circle b (r g.members[i].r))",
            "(defaults (stroke-width (count g.members (fn m true)))) (circle a)",
            "(defaults (stroke-width g[i].r)) (circle a) (circle b)",
        ],
    )
    def test_a_member_that_comes_later_or_the_whole_group(self, body):
        compile_error(f"(int i 0 (>= 0) (<= 1)) (scene s (group g {body}))")


@rule("self-reference", "no-dependency-cycles")
class TestReadsOfItselfByAShapeOfAMotif:
    MOTIF = "(motif d ((nonneg z 1) (nonneg w 2)) (circle c (r w))) "

    def test_a_shape_of_the_body(self):
        assert live(self.MOTIF + "(scene s (d q (x q.c.r)))")["q.x"] == 2

    @pytest.mark.parametrize(
        "arguments", ["(z q.z)", "(z q.w) (w q.z)", "(w q.c.r)", "(x q.x)", "(x q.y) (y q.x)"]
    )
    def test_a_cycle(self, arguments):
        compile_error(f"{self.MOTIF} (scene s (d q {arguments}))")
