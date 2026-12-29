"""Tests of docs/spec/core.md, written from the spec alone."""

import pytest

from ..live import live
from ..support import compile_error, rejected

rule = pytest.mark.rule


def fault(n: int, reason: str):
    return pytest.mark.xfail(strict=True, reason=f"FAULT types-{n}: {reason}")


def after(src: str, movement: str):
    """The page of a source after one press of a button with the movement."""
    page = live(f"{src} (button press {movement})")
    page.press("press")
    return page


XS = "(list[real] xs const@{5 6 7 8}) "


@rule("sugar-rewrites")
class TestRewrites:
    @pytest.mark.parametrize(
        "x, held",
        [
            ("xs[-2:]", [7, 8]),
            ("xs[-9:9]", [5, 6, 7, 8]),
            ("(collect ((x {1 2 3}) (y (range 0 x))) y)", [0, 0, 1, 0, 1, 2]),
            (
                "(collect ((a {1 2}) (b {3}) (c {5 6})) (+ (* a 100) (* b 10) c))",
                [135, 136, 235, 236],
            ),
            ("(collect ((x i {1 2}) (y j {3 4})) (+ (* i 10) j))", [0, 1, 10, 11]),
            ("(collect ((x xs) (x {1 2})) x)", [1, 2] * 4),
        ],
    )
    def test_a_list(self, x, held):
        assert live(f"{XS} (list[real] v {x})")["v"] == held

    def test_a_test_with_an_index(self):
        src = XS + "(list[real|none] v (collect ((x i xs)) (where (> i 1)) x))"
        assert live(src)["v"] == [7, 8]

    @pytest.mark.parametrize(
        "x",
        [
            "(cond ((> k 5) 1))",
            "(cond (else 1) ((> k 5) 1))",
            "(cond ((> k 5) 1 2) (else 1))",
            "(cond (else 1 2))",
        ],
    )
    def test_a_form_whose_conditions_do_not_hold(self, x):
        compile_error(f"(real k 1) (bool t true) (real v {x})")

    def test_a_move_from_a_value_that_reads_a_variable(self):
        page = live("(real k 1) (real f 5) (button b (move k (from (* 2 f)) (to 3) (duration 1)))")
        page.press("b")
        page.wait(0.5)
        assert page["k"] == 6.5

    def test_a_position_read_from_a_point_variable(self):
        src = "(point p [7 8]) (scene s (circle a (pos p)) (circle b (pos free@a.pos)))"
        page = after(src, "(jump p.y 0)")
        assert page.values("a.x", "a.y", "b.x", "b.y") == [7, 0, 7, 8]


@rule("like-copies")
class TestLike:
    def test_a_copy_of_a_copy(self):
        src = """(nonneg k 5) (scene s (circle a (r (* 2 k)) (pos [1 2])) (circle b (like a) (x 7))
            (circle c (like b) (fill #'red')) (circle d (like c) (pos [0 0])))"""
        page = after(src, "(jump k 6)")
        assert page.values("b.x", "b.y", "c.r", "c.x", "c.y", "d.x", "d.r") == [
            7,
            2,
            12,
            7,
            2,
            0,
            12,
        ]

    def test_a_movement_takes_the_items_of_another(self):
        page = live(
            "(real k 0) (real j 0) (movement m k (to 5) (duration 2))"
            " (movement n j (like m) (to 3)) (button b n)"
        )
        page.press("b")
        page.wait(1)
        assert page["j"] == pytest.approx(1.5)

    def test_a_shape_of_another_motif(self):
        compile_error(
            "(motif m ((real q 1)) (circle c)) (motif n ((real q 2)) (circle c))"
            " (scene s (m a (q 7)) (n b (like a)))"
        )


@rule("named-arguments-once")
class TestLikeTwice:
    def test_a_second_like(self):
        compile_error("(scene s (circle a (r 2)) (circle d (r 3)) (circle b (like a) (like d)))")


@rule("names-from-values", "declared-names", "declaration-names", "name-characters")
class TestNamesFromValues:
    @pytest.mark.parametrize("text", ["if", "circle", "list", "concat", "+", "true"])
    def test_a_name_that_no_declaration_may_take(self, text):
        rejected(f"(foreach w {{'{text}' 'other'}} (real @'{{w}}' 1))")

    @pytest.mark.parametrize("text", ["a b", "a.b", "12", "a_", ""])
    def test_a_string_that_spells_no_name(self, text):
        rejected(f"(foreach w {{'{text}' 'other'}} (real @'{{w}}' 1))")


@rule("names-from-values", "name-lookup")
class TestABuiltNameHidesABuiltIn:
    def test_a_written_name_hides_a_constant(self):
        assert live("(real pi 5) (real b pi)")["b"] == 5

    def test_a_built_name_hides_a_constant(self):
        assert live("(foreach w {'pi' 'e'} (real @'{w}' 5)) (real b pi)")["b"] == 5


@rule("foreach-bounded-length")
class TestCopies:
    def test_a_count_in_a_record_needs_an_upper_bound(self):
        compile_error("(record r (int n 3)) (foreach i r.n (real @'v-{i}' i))")
        src = "(record r (int n 2 (>= 0) (<= 4))) (foreach i r.n (real @'v-{i}' i))"
        assert live(src).values("v-1", "v-2") == [1, None]

    def test_a_copy_that_comes_back_keeps_its_attributes(self):
        page = live(
            "(int n 3 (>= 0) (<= 5)) (scene s (foreach i n (circle @'c-{i}' (r 1))))"
            " (button a (jump c-2.r 7)) (button b (jump n 1)) (button c (jump n 5))"
        )
        for b in "abc":
            page.press(b)
        assert page.values("c-2.r", "c-4.r") == [7, 1]


@rule("drag-group-shift")
class TestDragOfAGroup:
    def test_the_shift_at_the_press_plus_the_motion(self):
        page = live(
            "(scene s (group g (shift-x 10) (circle c (r 1)))) (canvas v s (on-drag g g.shift-x))"
        )
        page.pointer("c", "down", 10, 0)
        page.pointer("c", "move", 13, 4)
        assert page.values("g.shift-x", "g.shift-y", "c.x") == [13, 0, 0]


@rule("animation-step")
class TestAGroupInAGroup:
    def test_the_inner_group_has_its_own_rounds_and_defaults(self):
        page = live(
            "(real k 0) (real j 0) (button b (in-order (defaults (duration 2))"
            " (in-order (rounds 2) (defaults (duration 1)) (move k (to 1)) (move k (to 0)))"
            " (in-order (move j (to 1)))))"
        )
        page.press("b")
        page.wait(3.5)
        assert (page["k"], page["j"]) == (pytest.approx(0.5), 0)
        # The inner group sets no duration, so the move of j lasts the default 0 seconds.
        page.wait(0.6)
        assert page["j"] == 1


@rule("names-from-values", "declared-names", "declaration-names", "name-characters")
class TestNamesFromValuesInOtherPlaces:
    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle (name NAME)))",
            "(scene s (foreach w {NAME 'other'} (circle @'{w}')))",
            "(motif m () (foreach w {NAME 'other'} (circle @'{w}'))) (scene s (m a))",
        ],
    )
    @pytest.mark.parametrize("text", ["if", "a b"])
    def test_a_shape(self, src, text):
        rejected(src.replace("NAME", f"'{text}'"))


@rule("names-from-values", "name-lookup")
class TestABuiltNameOfAFunction:
    def test_it_hides_a_built_in_function(self):
        src = "(real a (max 1 2)) (func @'m{'ax'}' ((real a) (real b)) 7) (real c (max 1 2))"
        assert live(src).values("a", "c") == [2, 7]
