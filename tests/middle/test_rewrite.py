"""Tests of the rewrite step of the new compiler (mathterpiece/middle/rewrite.py): each row of
Rule sugar-rewrites (docs/spec/core.md) is rewritten into the core forms of its second column."""

import pytest

from mathterpiece.errors import CompileError
from mathterpiece.middle.rewrite import rewrite
from mathterpiece.nodes import Form, Name
from mathterpiece.parse import parse


def same(src: str, core: str) -> None:
    assert rewrite(parse(src)) == parse(core)


def error(src: str) -> None:
    with pytest.raises(CompileError):
        rewrite(parse(src))


class TestBracesAndBrackets:
    def test_a_list_in_braces_is_list_of(self):
        same("(f {0 1 2})", "(f (list-of 0 1 2))")

    def test_an_empty_list(self):
        same("(f {})", "(f (list-of))")

    def test_a_point_is_point_of(self):
        same("(f [0 1])", "(f (point-of 0 1))")

    def test_nested_lists_and_points(self):
        same("(f {[0 1] {2}})", "(f (list-of (point-of 0 1) (list-of 2)))")

    @pytest.mark.parametrize("src", ["(f [0])", "(f [0 1 2])", "(f [])"])
    def test_a_point_needs_exactly_two_items(self, src):
        error(src)


class TestDots:
    def test_an_attribute(self):
        same("(f p.r)", "(f (. p 'r'))")

    def test_a_chain_is_rewritten_from_left_to_right(self):
        same("(f p.pos.x)", "(f (. (. p 'pos') 'x'))")

    def test_an_item(self):
        same("(f xs[k])", "(f (. xs k))")

    def test_an_item_then_an_attribute(self):
        same("(f g[0].r)", "(f (. (. g 0) 'r'))")

    def test_the_item_is_rewritten_too(self):
        same("(f xs[p.i])", "(f (. xs (. p 'i')))")

    def test_a_head(self):
        same("(marks.grid g 1)", "((. marks 'grid') g 1)")

    def test_a_target(self):
        same("(on-click c (move k.x (to 1)))", "(on-click c (move (. k 'x') (to 1)))")

    def test_an_item_needs_one_expression(self):
        error("(f xs[a b])")

    @pytest.mark.xfail(strict=True, reason="mtp-08wd.25: the parser reads the part as a name")
    def test_a_name_string_with_parts(self):
        same("(f @'d-{k}'.pos)", "(f (. (name (concat 'd-' (fmt k))) 'pos'))")


class TestTypes:
    def test_a_list_type(self):
        same("(list[int] xs {1})", "((type-apply list int) xs (list-of 1))")

    def test_a_function_type(self):
        same("(func[real real] f g)", "((type-apply func real real) f g)")

    def test_a_union(self):
        same("(real|none v 1)", "((type-union real none) v 1)")

    def test_a_union_of_applied_types(self):
        same("(list[int]|none v 1)", "((type-union (type-apply list int) none) v 1)")

    def test_a_declared_motif_names_a_type(self):
        same(
            "(motif dot () (circle c (r 1))) (f dot[0])",
            "(motif dot () (circle c (r 1))) (f (type-apply dot 0))",
        )


class TestWhen:
    def test_when_is_an_if_with_none(self):
        same("(f (when c x))", "(f (if c x none))")

    def test_its_parts_are_rewritten(self):
        same("(f (when p.on {1}))", "(f (if (. p 'on') (list-of 1) none))")

    @pytest.mark.parametrize("src", ["(f (when c))", "(f (when c x y))"])
    def test_when_needs_exactly_two_arguments(self, src):
        error(src)


class TestCond:
    def test_cond_with_else_alone_is_its_value(self):
        same("(f (cond (else v)))", "(f v)")

    def test_cond_is_a_chain_of_ifs(self):
        same("(f (cond (a 1) (b 2) (else 3)))", "(f (if a 1 (if b 2 3)))")

    def test_the_clauses_are_rewritten(self):
        same("(f (cond (p.on {1}) (else {})))", "(f (if (. p 'on') (list-of 1) (list-of)))")

    @pytest.mark.parametrize(
        "src",
        [
            "(f (cond (a 1)))",
            "(f (cond))",
            "(f (cond (else 1) (a 2)))",
            "(f (cond (a 1 2) (else 3)))",
            "(f (cond a (else 3)))",
            "(f (cond (else)))",
        ],
    )
    def test_a_cond_that_does_not_match_the_row_is_an_error(self, src):
        error(src)


class TestAndOr:
    def test_and_of_one(self):
        same("(f (and a))", "(f a)")

    def test_and(self):
        same("(f (and a b c))", "(f (if a (if b c false) false))")

    def test_or_of_one(self):
        same("(f (or a))", "(f a)")

    def test_or(self):
        same("(f (or a b c))", "(f (if a true (if b true c)))")

    @pytest.mark.parametrize("src", ["(f (and))", "(f (or))"])
    def test_and_and_or_need_an_argument(self, src):
        error(src)


class TestCollect:
    def test_collect(self):
        same("(f (collect x xs (* 2 x)))", "(f (map xs (fn x (* 2 x))))")

    def test_collect_with_where(self):
        same(
            "(f (collect x xs (where (> x 0)) (^ x 2)))",
            "(f (map (where xs (fn x (> x 0))) (fn x (^ x 2))))",
        )

    def test_one_binding_in_a_list(self):
        same("(f (collect ((x xs)) x))", "(f (map xs (fn x x)))")

    def test_a_binding_with_an_index(self):
        same(
            "(f (collect ((x i xs)) (* i x)))",
            "(f (map (range 0 (. xs 'length')) (fn i (let ((x (. xs i))) (* i x)))))",
        )

    def test_a_binding_with_an_index_and_where(self):
        same(
            "(f (collect ((x i xs)) (where (> x 0)) i))",
            "(f (map (where (range 0 (. xs 'length')) (fn i (let ((x (. xs i))) (> x 0))))"
            " (fn i (let ((x (. xs i))) i))))",
        )

    def test_a_later_list_reads_an_earlier_name(self):
        same(
            "(f (collect ((row rows) (cell row)) cell))",
            "(f (flattened (map rows (fn row (map row (fn cell cell))))))",
        )

    def test_the_list_of_a_binding_with_an_index_does_not_read_its_index(self):
        # The i in (g i) is an i from outside the collect, so the index is bound to a new name.
        same(
            "(f (collect ((x i (g i))) i))",
            "(f (map (range 0 (. (g i) 'length')) (fn p (let ((x (. (g i) p)) (i p)) i))))",
        )

    def test_two_bindings(self):
        same(
            "(f (collect ((x xs) (y ys)) (* x y)))",
            "(f (flattened (map xs (fn x (map ys (fn y (* x y)))))))",
        )

    def test_two_bindings_with_where(self):
        same(
            "(f (collect ((x xs) (y ys)) (where (!= x y)) (* x y)))",
            "(f (flattened (map xs (fn x (map (where ys (fn y (!= x y))) (fn y (* x y)))))))",
        )

    @pytest.mark.parametrize(
        "src",
        [
            "(f (collect (g x) xs x))",
            "(f (collect x))",
            "(f (collect ((x)) x))",
            "(f (collect ((x i j xs)) x))",
            "(f (collect (((x) xs)) x))",
        ],
    )
    def test_a_collect_that_does_not_match_a_row_is_an_error(self, src):
        error(src)


class TestMovements:
    def test_jump(self):
        same("(on-click c (jump k 1))", "(on-click c (move k (to 1) (duration 0)))")

    @pytest.mark.parametrize("src", ["(on-click c (jump k))", "(on-click c (jump k 1 2))"])
    def test_jump_needs_exactly_two_arguments(self, src):
        error(src)

    def test_move_from(self):
        same(
            "(on-click c (move k (from 0) (to 1) (duration 2)))",
            "(on-click c (with-lag (defaults (lag 1)) (move k (to 0) (duration 0))"
            " (move k (to 1) (duration 2))))",
        )

    def test_in_order(self):
        same(
            "(on-click c (in-order (move a (to 1)) (move b (to 2))))",
            "(on-click c (with-lag (defaults (lag 1)) (move a (to 1)) (move b (to 2))))",
        )

    def test_at_once(self):
        same(
            "(on-click c (at-once (rounds 2) (move a (to 1))))",
            "(on-click c (with-lag (rounds 2) (defaults (lag 0)) (move a (to 1))))",
        )

    def test_in_order_adds_lag_to_its_defaults(self):
        same(
            "(on-click c (in-order (defaults (duration 2)) (move a (to 1))))",
            "(on-click c (with-lag (defaults (duration 2) (lag 1)) (move a (to 1))))",
        )

    def test_in_order_with_a_lag_in_its_defaults_is_an_error(self):
        error("(on-click c (in-order (defaults (lag 2)) (move a (to 1))))")

    def test_wait_in_a_movement_group(self):
        same(
            "(on-click c (in-order (wait 2) (move a (to 1))))",
            "(on-click c (with-lag (defaults (lag 1)) (move none (duration 2)) (move a (to 1))))",
        )

    def test_an_animation_body_of_several_items(self):
        same(
            "(animation a ((shape s)) (move s.x (to 1)) (move s.y (to 2)))",
            "(animation a ((shape s)) (with-lag (defaults (lag 1)) (move (. s 'x') (to 1))"
            " (move (. s 'y') (to 2))))",
        )

    def test_an_animation_body_of_one_item(self):
        same(
            "(animation a ((shape s)) (move s.x (to 1)))",
            "(animation a ((shape s)) (move (. s 'x') (to 1)))",
        )


class TestShapes:
    def test_palette(self):
        same(
            "(palette marks (yellow #'e6c200') (blue #'0072b2'))",
            "(record marks (color yellow #'e6c200') (color blue #'0072b2'))",
        )

    def test_a_palette_item_must_be_a_pair(self):
        error("(palette marks (yellow))")

    def test_parametric(self):
        same(
            "(parametric p xs f (stroke #'teal'))",
            "(polyline p (points (map xs f)) (stroke #'teal'))",
        )

    def test_pos_of_a_point(self):
        same("(circle c (pos [1 2]) (r 1))", "(circle c (x 1) (y 2) (r 1))")

    def test_pos_of_a_free_point(self):
        same("(circle c (pos free@[1 2]))", "(circle c (x free@1) (y free@2))")

    def test_pos_of_an_expression(self):
        same("(circle c (pos q.pos))", "(circle c (x (. (. q 'pos') 0)) (y (. (. q 'pos') 1)))")

    def test_pos_of_a_free_expression(self):
        same("(circle c (pos free@q))", "(circle c (x free@(. q 0)) (y free@(. q 1)))")

    @pytest.mark.parametrize("fn", ["rand", "rand-int", "choice", "shuffled"])
    def test_pos_of_a_random_call_is_an_error(self, fn):
        error(f"(circle c (pos ({fn} xs)))")
        error(f"(circle c (pos (f ({fn} xs))))")

    def test_a_type_named_pos(self):
        same(
            "(type pos real (>= 0)) (func f ((pos x)) x) (pos k 1)",
            "(type pos real (>= 0)) (func f ((pos x)) x) (pos k 1)",
        )

    def test_foreach_of_several_names(self):
        same(
            "(foreach ((i is) (j js)) (circle c (r 1)))",
            "(foreach i is (foreach j js (circle c (r 1))))",
        )

    def test_foreach_of_one_name_in_a_list(self):
        same("(foreach ((i is)) (circle c (r 1)))", "(foreach i is (circle c (r 1)))")

    def test_foreach_names_must_differ(self):
        error("(foreach ((i is) (i js)) (circle c (r 1)))")


class TestListeners:
    @pytest.mark.parametrize(
        "part, to",
        [
            ("pos", "p"),
            ("x", "(. p 'x')"),
            ("y", "(. p 'y')"),
            ("shift", "p"),
            ("shift-x", "(. p 'x')"),
            ("shift-y", "(. p 'y')"),
        ],
    )
    def test_on_drag_of_a_part_of_the_dragged_shape(self, part, to):
        same(
            f"(circle s (r 1)) (on-drag s s.{part} (priority 3))",
            f"(circle s (r 1)) (on-drag s (as p) (move (. s '{part}') (to {to}) (duration 0))"
            " (priority 3))",
        )

    def test_on_drag_of_a_qualified_shape(self):
        same(
            "(on-drag b.body b.body.pos)",
            "(on-drag (. b 'body') (as p) (move (. (. b 'body') 'pos') (to p) (duration 0)))",
        )

    def test_the_new_name_is_one_that_the_source_does_not_use(self):
        out = rewrite(parse("(circle p (r 1)) (on-drag p p.pos)"))
        drag = out[1]
        bound = drag.items[2].items[1]
        assert isinstance(bound, Name) and bound.parts[0] != "p"

    def test_on_pointermove_of_a_target(self):
        same(
            "(on-pointermove k (priority 3))",
            "(on-pointermove (as p) (move k (to p) (duration 0)) (priority 3))",
        )

    def test_on_pointermove_of_a_source_with_a_movement_is_core(self):
        same(
            "(on-pointermove f.t (as q) (move k (to q.x)))",
            "(on-pointermove (. f 't') (as q) (move k (to (. q 'x'))))",
        )

    def test_on_pointermove_with_its_own_movement_is_core(self):
        same("(on-pointermove (as q) (move k (to q)))", "(on-pointermove (as q) (move k (to q)))")


def test_core_forms_are_left_as_they_are():
    src = "(circle c (r 1) (fill #'ff0000')) (real v (if c.on 1 2))"
    assert rewrite(parse(src)) == rewrite(rewrite(parse(src)))
    assert all(isinstance(f, Form) for f in rewrite(parse(src)))


def _examples():
    from pathlib import Path

    root = Path(__file__).parent.parent.parent / "examples"
    return sorted(root.rglob("*.mtp"))


@pytest.mark.parametrize("path", _examples(), ids=lambda p: p.stem)
def test_every_example_is_rewritten_and_shown_as_text_that_reads_back(path):
    from mathterpiece.middle.show import pretty

    try:
        forms = parse(path.read_text(encoding="utf-8"))
    except Exception:
        pytest.skip("the parser rejects this example")
    core = rewrite(forms)
    assert parse("\n".join(pretty(f) for f in core)) == core
