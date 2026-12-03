"""Conformance tests of the rule writable-targets (docs/spec/well-formedness.md)."""

from ._shared import (
    accepted,
    compile_error,
    mtpc,
    pytest,
    rule,
)


def button(target: str, to: str = "2") -> str:
    return f"(button b (move {target} (to {to}) (duration 0)))"


def drag(scene: str, target: str) -> str:
    return f"(scene s {scene}) (canvas v s (on-drag c {target}))"


def on_show(attr: str, to: str) -> str:
    return (
        f"(canvas v s (on-show c (at-once (move c.drawn (to 1) (duration 1))"
        f" (move c.opacity (to 1) (duration 0)) (move c.{attr} (to {to}) (duration 1)))))"
    )


@rule("writable-targets")
class TestFreeContainers:
    def test_a_free_variable(self):
        accepted("(real k 0) " + button("k"))

    def test_a_free_attribute(self):
        accepted("(scene s (circle c (r 1))) " + button("c.r"))

    @pytest.mark.parametrize(
        "src",
        [
            "(real a 0) (real k (* 2 a)) " + button("k"),
            "(real k const@0) " + button("k"),
            "(real a 1 (>= 0)) (scene s (circle c (r (* 2 a)))) " + button("c.r"),
        ],
    )
    def test_a_bound_or_const_container(self, src):
        compile_error(src)

    def test_a_target_that_is_not_a_name(self):
        compile_error("(real k 0) " + button("(+ k 1)"))

    def test_a_slider_writes_to_a_free_variable_only(self):
        accepted("(real k 0) (slider sl k (from 0) (to 1))")
        compile_error("(real a 0) (real k (* 2 a)) (slider sl k (from 0) (to 1))")


@rule("writable-targets")
class TestTargetsThatStandForSeveralContainers:
    def test_the_pos_of_a_shape_whose_x_and_y_are_free(self):
        accepted(drag("(circle c (r 1))", "c.pos"))

    @pytest.mark.parametrize("x", ["a", "(* 2 a)"])
    def test_the_pos_of_a_shape_whose_x_is_bound(self, x):
        compile_error("(real a 1) " + drag(f"(circle c (r 1) (x {x}))", "c.pos"))

    def test_the_y_of_a_shape_whose_x_is_bound(self):
        accepted("(real a 1) " + drag("(circle c (r 1) (x (* 2 a)))", "c.y"))

    def test_an_attribute_of_a_group_whose_members_are_all_free(self):
        accepted("(scene s (group g (circle a (r 1)) (circle d (r 2)))) " + button("g.r"))

    def test_an_attribute_of_a_group_with_a_bound_member(self):
        compile_error(
            "(real k 1 (>= 0)) (scene s (group g (circle a (r 1)) (circle d (r (* 2 k))))) "
            + button("g.r")
        )

    def test_an_attribute_of_a_collection_with_no_members(self):
        compile_error("(scene s (group g)) " + button("g.r"))

    @pytest.mark.parametrize(
        "shape",
        [
            "(line l (from [0 0]) (to [1 1]))",
            "(triangle l (a [0 0]) (b [1 0]) (c [0 1]))",
            "(polyline l (points {[0 0] [1 0] [0 1]}))",
            "(polygon l (points {[0 0] [1 0] [0 1]}))",
        ],
    )
    @pytest.mark.parametrize("attr, to", [("x", "2"), ("y", "2"), ("pos", "[2 2]")])
    def test_the_x_the_y_and_the_pos_of_a_shape_of_points_that_are_free(self, shape, attr, to):
        accepted(f"(scene s {shape}) " + button(f"l.{attr}", to))

    @pytest.mark.parametrize(
        "shape",
        [
            "(line l (from [0 0]) (to [k 1]))",
            "(triangle l (a [0 0]) (b [1 0]) (c [0 k]))",
            "(polyline l (points {[0 0] [1 0] [0 k]}))",
            "(polygon l (points {[0 0] [1 0] [k 1]}))",
        ],
    )
    @pytest.mark.parametrize("attr, to", [("x", "2"), ("y", "2"), ("pos", "[2 2]")])
    def test_the_x_the_y_and_the_pos_of_a_shape_with_a_bound_point(self, shape, attr, to):
        compile_error(f"(real k 0) (scene s {shape}) " + button(f"l.{attr}", to))


@rule("writable-targets")
class TestItemsAndMembersByIndex:
    @pytest.mark.parametrize("index", ["0", "-1", "i"])
    def test_an_item_of_a_list_chosen_by_a_known_index(self, index):
        accepted("(list[real] xs {1 2 3}) (int i const@1) " + button(f"xs[{index}]", "5"))

    def test_an_item_of_a_list_chosen_while_drawing(self):
        compile_error("(list[real] xs {1 2 3}) (int i 0) " + button("xs[i]", "5"))

    def test_a_member_of_a_group_chosen_by_a_known_index(self):
        accepted("(scene s (group g (circle a (r 1)) (circle d (r 2)))) " + button("g[1].r"))

    def test_a_member_of_a_group_chosen_while_drawing(self):
        compile_error(
            "(int i 0 (>= 0) (<= 1)) (scene s (group g (circle a (r 1)) (circle d (r 2)))) "
            + button("g[i].r")
        )


@rule("writable-targets")
class TestOnShowAndOnHide:
    @pytest.mark.parametrize("attr, to", [("r", "2"), ("x", "0")])
    def test_a_movement_of_an_on_show_writes_to_a_bound_attribute_of_its_shape(self, attr, to):
        accepted("(real k 1 (>= 0)) (scene s (circle c (r (* 2 k)) (x k))) " + on_show(attr, to))

    def test_a_movement_of_an_on_hide_writes_to_a_bound_attribute_of_its_shape(self):
        accepted(
            "(real k 1 (>= 0)) (scene s (circle c (r (* 2 k))))"
            " (canvas v s (on-hide c (at-once (move c.drawn (to 0) (duration 1))"
            " (move c.opacity (to 0) (duration 0)) (move c.r (to 0) (duration 1)))))"
        )


@rule("writable-targets")
class TestMovementsInTheBodyOfAnAnimation:
    @pytest.mark.parametrize("use", ["", "(button b (go))", "(button b (in-order (go) (wait 1)))"])
    @pytest.mark.parametrize("value", ["const@3", "(* 2 k)"])
    def test_a_variable_that_is_not_free(self, use, value):
        compile_error(f"(real k 1) (real c {value}) (animation go () (move c (to 1))) {use}")

    def test_a_free_variable(self):
        accepted("(real c 3) (animation go () (move c (to 1))) (button b (go))")

    @pytest.mark.parametrize("use", ["", "(button b (go))"])
    def test_an_attribute_that_is_not_free(self, use):
        scene = "(real k 1) (scene s (circle c (x {}))) "
        go = "(animation go () (move c.x (to 1))) "
        accepted(scene.format("2") + go + use)
        compile_error(scene.format("const@2") + go + use)
        compile_error(scene.format("k") + go + use)

    def test_an_animation_used_in_the_body_of_another(self):
        src = (
            "(real c {}) (animation go () (move c (to 1))) (animation two () (in-order (go) (go)))"
        )
        accepted(src.format("3") + "(button b (two))")
        compile_error(src.format("const@3") + "(button b (two))")

    def test_an_attribute_of_the_shape_that_is_an_argument(self):
        src = (
            "(real k 1) (scene s (circle c (x k)) (circle d (r const@2)) (circle e))"
            " (animation go ((circle w)) (at-once (move w.x (to 1)) (move w.r (to 1))))"
            " (animation two ((circle w)) (in-order (go w) (wait 1))) "
        )
        for use in ("(go {})", "(two {})", "(in-order (wait 1) (go {}))"):
            accepted(src + f"(button b {use.format('e')})")
            compile_error(src + f"(button b {use.format('c')})")
            compile_error(src + f"(button b {use.format('d')})")

    def test_a_seed_that_is_the_argument(self):
        src = "(import rand dice-roll) (rand-seed s {}) (button b (dice-roll s))"
        accepted(src.format("1"))
        compile_error(src.format("const@1"))

    @pytest.mark.parametrize("params, use", [("", "(go)"), ("(circle w)", "(go c)")])
    def test_a_movement_of_an_on_show_may_write_to_a_bound_attribute(self, params, use):
        c = "w" if params else "c"
        src = (
            "(real k 1 (>= 0)) (scene s (circle c (r (* 2 k))))"
            f" (animation go ({params}) (at-once (move {c}.drawn (to 1) (duration 1))"
            f" (move {c}.opacity (to 1)) (move {c}.r (to 2) (duration 1))))"
        )
        accepted(src + f" (canvas v s (on-show c {use}))")
        compile_error(src + f" (canvas v s (on-click c {use}))")


COPIES = "(real k 1 (>= 0)) (real fixed const@1) (scene s (group g (foreach i 2 {}))) "
CIRCLE = "(circle @'c-{i}' (r free@1) (x k) (y fixed))"
MOTIF = "(motif m ((real a 0) ((int (>= 0)) n const@2)) (circle c (x a) (y 0)) (real w (* 2 a))) "


def each(target: str, names: str = "p g.members") -> str:
    return f"(canvas v s (foreach {names} (on-click p (move {target} (to 2)))))"


@rule("writable-targets")
class TestCopiesOfAForeach:
    @pytest.mark.parametrize("label", ["x", "y"])
    @pytest.mark.parametrize(
        "write",
        [
            button("c-0.{}"),
            button("(. (name 'c-1') '{}')"),
            button("g[1].{}"),
            button("(. (. g 'c-0') '{}')"),
            "(slider sl c-0.{} (from 0) (to 2))",
            each("p.{}"),
            each("p.{}", "p {{c-0 c-1}}"),
            "(canvas v s (foreach j 2 (on-click @'c-{{j}}' (move @'c-{{j}}'.{} (to 2)))))",
            "(canvas v s (let ((p c-0)) (on-click p (move p.{} (to 2)))))",
            "(animation a ((circle p)) (move p.{} (to 2))) (button b (a c-0))",
            "(animation a ((circle p)) (move p.{} (to 2))) (button b (in-order (wait 1) (a c-0)))",
        ],
    )
    def test_a_bound_or_const_attribute_of_a_copy(self, write, label):
        compile_error(COPIES.format(CIRCLE) + write.format(label))
        accepted(COPIES.format(CIRCLE) + write.format("r"))

    def test_the_pos_of_a_copy_whose_x_is_bound(self):
        compile_error(COPIES.format(CIRCLE) + "(canvas v s (on-drag c-0 c-0.pos))")
        compile_error(
            COPIES.format(CIRCLE) + "(canvas v s (foreach p g.members (on-drag p p.pos)))"
        )
        free = CIRCLE.replace("(x k)", "(x free@k)").replace("(y fixed)", "(y free@fixed)")
        accepted(COPIES.format(free) + "(canvas v s (foreach p g.members (on-drag p p.pos)))")

    def test_copies_with_no_name(self):
        compile_error(COPIES.format("(circle_ (x k))") + each("p.x"))
        compile_error(COPIES.format("(circle_ (x k))") + button("g[0].x"))
        accepted(COPIES.format("(circle_ (x k))") + each("p.y"))

    def test_a_spread_over_copies(self):
        compile_error(COPIES.format("(circle_ (r k))") + button("g.r"))
        accepted(COPIES.format("(circle_ (r 1) (x k))") + button("g.r"))

    def test_a_spread_over_the_shapes_in_a_group_in_the_group(self):
        inner = "(circle_ (r 1)) (group_ (circle_ (r {})))"
        compile_error(COPIES.format(inner.format("k")) + button("g.r"))
        accepted(COPIES.format(inner.format("2")) + button("g.r"))

    def test_an_attribute_that_reads_a_name_of_a_let_or_a_foreach(self):
        compile_error(
            COPIES.format("(let ((q (* 2 k))) (circle @'c-{i}' (x q)))") + button("c-0.x")
        )
        accepted(COPIES.format("(let ((q (* 2 i))) (circle @'c-{i}' (x q)))") + button("c-0.x"))
        compile_error(
            "(real k 1) (scene s (group g (foreach q {k (* 2 k)} (circle_ (x q))))) " + each("p.x")
        )
        accepted("(scene s (group g (foreach q {1 2} (circle_ (x q))))) " + each("p.x"))

    def test_an_attribute_that_reads_a_copy(self):
        src = COPIES.format("(circle @'c-{i}') (circle @'d-{i}' (x @'c-{i}'.x))")
        compile_error(src + button("d-0.x"))
        accepted(src + button("c-0.x"))

    def test_an_attribute_bound_by_the_defaults_of_a_group(self):
        src = "(real k 1 (>= 0)) (scene s (group g (defaults (stroke-width k)) (foreach i 2 {})))"
        compile_error(src.format("(circle @'c-{i}')") + button("c-0.stroke-width"))
        accepted(src.format("(circle @'c-{i}' (stroke-width 1))") + button("c-0.stroke-width"))
        accepted(src.format("(circle @'c-{i}')") + button("c-0.opacity", "0"))

    @pytest.mark.parametrize("target", ["m-0.a", "g[1].a", "m-0.x"])
    def test_a_parameter_of_a_copy_of_a_motif(self, target):
        src = MOTIF + COPIES.format("(m @'m-{i}' {})")
        accepted(src.replace("{}", "") + button(target))
        bound = "(x k)" if target == "m-0.x" else "(a k)"
        compile_error(src.replace("{}", bound) + button(target))

    @pytest.mark.parametrize("target", ["m-0.n", "m-0.w", "m-0.c.x", "g[0].w"])
    def test_a_bound_or_const_part_of_a_copy_of_a_motif(self, target):
        compile_error(MOTIF + COPIES.format("(m @'m-{i}')") + button(target))
        accepted(MOTIF + COPIES.format("(m @'m-{i}')") + button("m-0.c.y"))

    def test_a_copy_of_a_variant(self):
        src = "(variant d ((real a 0)) (circle (x a))) " + COPIES.format("(d @'d-{i}')")
        accepted(src + button("d-0.a") + button("d-0.r").replace(" b ", " b2 "))
        compile_error(src + button("d-0.x"))

    @pytest.mark.parametrize("value", ["(* 2 k)", "const@3", "(* 2 fixed)"])
    def test_a_variable_that_a_foreach_declares(self, value):
        src = "(real k 1) (real fixed const@1) (foreach i 2 (real @'v-{i}' {}))"
        compile_error(src.replace("{}", value) + button("v-0"))
        accepted(src.replace("{}", "(* 2 i)") + button("v-0"))

    def test_the_shapes_of_the_body_of_a_motif_that_a_foreach_makes(self):
        src = "(motif m ((real a 0)) (foreach j 2 (circle @'c-{j}' (x a)))) (scene s (m d))"
        compile_error(src + button("d.c-0.x"))
        accepted(src + button("d.c-0.r"))

    def test_the_branch_taken_in_a_copy_is_the_one_that_is_read(self):
        x = "(x (if (= i 0) 3 (* k @'c-{(- i 1)}'.x)))"
        src = "(real k 1) (scene s (group g (foreach i 2 (circle @'c-{i}' (r 1) X))))"
        src = src.replace("X", x)
        accepted(src + button("c-0.x"))
        accepted(src + button("g[0].x"))
        compile_error(src + button("c-1.x"))
        compile_error(src + button("g[1].x"))


# Two variables and two circles whose names are built from values.
REALS = "(real a 1) (foreach i 2 (real @'v-{{i}}' {0})) "
CIRCLES = "(real a 1 (>= 0)) (scene s (foreach i 2 (circle @'c-{{i}}' (r {0})))) "


def written_to(d: dict) -> list:
    """The containers that the sliders and the movements of a document write to."""
    out = [o["target"] for o in d["objects"] if o.get("target")]
    out += [o["steps"][1] for o in d["objects"] if o.get("steps")]
    return out


@rule("writable-targets")
class TestNamesBuiltFromValues:
    def test_a_movement_in_the_foreach_that_declares_the_variable(self):
        d = mtpc("(foreach i 2 (real @'v-{i}' 0) (button @'b-{i}' (move @'v-{i}' (to 1))))")
        assert written_to(d) == [[d["names"]["v-0"], None], [d["names"]["v-1"], None]]

    @pytest.mark.parametrize("target", ["@'v-{1}'", "(name 'v-1')", "v-1"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move {0} (to 1)))", "(slider sl {0} (from 0) (to 1))"]
    )
    def test_a_writer_outside_the_foreach(self, target, writer):
        d = mtpc(REALS.format(0) + writer.format(target))
        assert written_to(d) == [[d["names"]["v-1"], None]]

    @pytest.mark.parametrize("target", ["@'c-{1}'.r", "(. (name 'c-1') 'r')", "c-1.r"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move {0} (to 1)))", "(slider sl {0} (from 0) (to 1))"]
    )
    def test_an_attribute_of_a_shape(self, target, writer):
        d = mtpc(CIRCLES.format(1) + writer.format(target))
        assert written_to(d) == [[d["names"]["c-1"], "r"]]

    @pytest.mark.parametrize("value", ["(* 2 a)", "const@0"])
    @pytest.mark.parametrize("target", ["@'v-{1}'", "v-1"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move {0} (to 1)))", "(slider sl {0} (from 0) (to 1))"]
    )
    def test_a_variable_that_is_not_free(self, value, target, writer):
        compile_error(REALS.format(value) + writer.format(target))

    @pytest.mark.parametrize("value", ["(* 2 a)", "const@1"])
    @pytest.mark.parametrize("target", ["@'c-{1}'.r", "c-1.r"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move {0} (to 1)))", "(slider sl {0} (from 0) (to 1))"]
    )
    def test_an_attribute_that_is_not_free(self, value, target, writer):
        compile_error(CIRCLES.format(value) + writer.format(target))

    @pytest.mark.parametrize("k, ok", [(0, True), (1, False)])
    def test_each_copy_is_free_or_bound_on_its_own(self, k, ok):
        src = (
            "(scene s (foreach i 2 (circle @'c-{i}' (r (if (= i 0) 1 (* 2 @'c-{(- i 1)}'.r))))))"
            f" (button b (move @'c-{{{k}}}'.r (to 1)))"
        )
        accepted(src) if ok else compile_error(src)

    def test_the_guards_of_a_writer(self):
        src = "(slider s @'v-{{0}}' (from 0) (to 1) (<= @'v-{{{0}}}' {1}))"
        accepted(REALS.format(0) + src.format(0, "@'v-{1}'"))
        compile_error(REALS.format(0) + src.format(1, 1))
        compile_error(REALS.format(0) + src.format(0, "(+ 1 @'v-{0}')"))

    @pytest.mark.parametrize("read", ["c-{}.r", "@'c-{{{}}}'.r"])
    def test_the_attributes_of_two_copies_are_two_containers(self, read):
        src = CIRCLES.format(1)
        one, two = read.format(0), read.format(1)
        slider = "(slider sl W (from 0) (to 2) (<= A 1))".replace("W", one)
        accepted(src + slider.replace("A", one))
        compile_error(src + slider.replace("A", two))
        moves = "(button b (at-once (move {} (to 2)) (move {} (to 3))))"
        accepted(src + moves.format(one, two))
        compile_error(src + moves.format(one, one))

    @pytest.mark.parametrize("k", [0, 1])
    def test_two_movements_at_once(self, k):
        src = REALS.format(0) + (
            "(button b (at-once (move @'v-{0}' (to 1)) (move @'v-{%d}' (to 2))))" % k
        )
        compile_error(src) if k == 0 else accepted(src)
