"""Conformance tests of the rule writable-targets (docs/spec/well-formedness.md)."""

from ._shared import (
    CompileError,
    accepted,
    compile_error,
    moves,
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

    @pytest.mark.parametrize("shape", ["(circle c (r 1){})", "(group c{} (circle d (r 1)))"])
    def test_the_shift_of_a_shape_whose_shift_x_and_shift_y_are_free(self, shape):
        accepted(f"(scene s {shape.format('')}) " + button("c.shift", "[2 3]"))
        accepted(drag(shape.format(""), "c.shift"))

    @pytest.mark.parametrize("shape", ["(circle c (r 1){})", "(group c{} (circle d (r 1)))"])
    @pytest.mark.parametrize("part", ["(shift-x (* 2 a))", "(shift-y a)", "(shift-x const@1)"])
    def test_the_shift_of_a_shape_whose_shift_x_or_shift_y_is_not_free(self, shape, part):
        src = f"(real a 1) (scene s {shape.format(' ' + part)}) "
        compile_error(src + button("c.shift", "[2 3]"))
        compile_error("(real a 1) " + drag(shape.format(" " + part), "c.shift"))

    def test_a_write_to_the_shift_leaves_the_shift_x_and_the_shift_y_free(self):
        d = mtpc(
            "(scene s (circle c (r 1))) (button b (move c.shift (to [2 3]) (duration 1)))"
            " (slider sl c.shift-x (from 0) (to 5))"
        )
        c = d["names"]["c"]
        attrs = d["objects"][c]["attrs"]
        assert attrs["shift-x"]["free"] == 0
        assert attrs["shift-y"]["free"] == 0
        assert d["objects"][d["names"]["sl"]]["target"] == [[c, "shift-x"]]
        assert [m["target"] for m in moves(d)] == [[[c, "shift"]]]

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


def slider_target(src: str) -> list:
    d = mtpc(src)
    return d["objects"][d["names"]["sl"]]["target"]


@rule("writable-targets")
class TestAPartOfTheShift:
    @pytest.mark.parametrize("shape", ["(circle c (r 1))", "(group c (circle d (r 1)))"])
    @pytest.mark.parametrize("part, axis", [("x", "x"), ("[0]", "x"), ("y", "y"), ("[1]", "y")])
    def test_a_part_of_the_shift_is_the_shift_x_or_the_shift_y(self, shape, part, axis):
        src = f"(scene s {shape}) (slider sl {{}} (from 0) (to 1))"
        dot = "" if part.startswith("[") else "."
        written = slider_target(src.format(f"c.shift{dot}{part}"))
        assert written == slider_target(src.format(f"c.shift-{axis}"))
        assert written[0] is not None

    def test_a_part_of_the_shift_that_is_bound(self):
        src = (
            "(real k 1) (scene s (circle c (r 1) (shift-x (* 2 k)))) (slider sl {} (from 0) (to 1))"
        )
        compile_error(src.format("c.shift.x"))
        accepted(src.format("c.shift.y"))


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

    @pytest.mark.parametrize("use", ["(go {})", "(two {})", "(in-order (wait 1) (go {}))"])
    @pytest.mark.parametrize("scene", ["(circle c (x k))", "(circle c (r const@2))"])
    def test_an_attribute_of_the_shape_that_is_an_argument(self, scene, use):
        # The body is checked once, for every circle (Rule check-bodies-once), so it is a compile
        # error when one circle has an x or an r that is not free, whatever the argument.
        src = (
            "(real k 1) (scene s {} (circle e))"
            " (animation go ((circle w)) (at-once (move w.x (to 1)) (move w.r (to 1))))"
            " (animation two ((circle w)) (in-order (go w) (wait 1))) "
        )
        accepted(src.format("(circle c)") + f"(button b {use.format('e')})")
        compile_error(src.format(scene) + f"(button b {use.format('e')})")
        compile_error(src.format(scene) + f"(button b {use.format('c')})")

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


@rule("writable-targets")
@rule("check-bodies-once")
class TestMovementsInTheBodyOfAFunction:
    # The body of a function is checked once, whether or not anything calls it.
    BOUND = "(real k 1 (>= 0)) (scene s (circle c (r (+ k 1))) (circle e (r 1))) "

    @pytest.mark.parametrize("use", ["", "(button b (grow))"])
    def test_an_attribute_that_is_not_free(self, use):
        grow = "(func[movement] grow () (move {}.r (to 3) (duration 1))) "
        compile_error(self.BOUND + grow.format("c") + use)
        accepted(self.BOUND + grow.format("e") + use)

    def test_a_variable_that_is_not_free(self):
        compile_error("(real k 1) (real j (* 2 k)) (func[movement] f () (move j (to 1)))")
        accepted("(real k 1) (func[movement] f () (move k (to 1)))")

    def test_a_shape_that_is_a_parameter(self):
        # w may be c, whose r is bound, so the body is a compile error even when called with e.
        g = "(func[movement] g ((circle w)) (move w.r (to 3) (duration 1))) (button b (g e))"
        compile_error(self.BOUND + g)
        accepted(self.BOUND.replace("(+ k 1)", "2") + g)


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
        src = "(variant d ((real a 0)) (circle_ (x a))) " + COPIES.format("(d @'d-{i}')")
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
    out = [ref for o in d["objects"] for ref in o.get("target", [])]
    return out + [ref for m in moves(d) for ref in m["target"]]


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
            f"(button b (at-once (move @'v-{{0}}' (to 1)) (move @'v-{{{k}}}' (to 2))))"
        )
        compile_error(src) if k == 0 else accepted(src)


# Two const strings, a string known only while drawing, and things to write to.
NAMED = (
    "(string f const@'shift-x') (string fx const@'x') (string fr const@'r') (string drawn 'x')"
    " (bool pick true) (real q 1 (>= 0)) (point pt [0 0])"
    " (record rr (real n 1) (bool b true) (string t 'a') (list[int] l {0 1})"
    " ((modular real 0 360) d 0))"
    " (scene s (group g (circle a (r 1)) (circle e (r 2))) (circle c (r const@1))"
    " (circle bd (r (* 2 q))) (line ln (to [1 1])) (text tx 'hi')) (canvas v s) "
)


# NAMED with every attribute of its circles free, so that an animation whose parameter may name
# any circle and any attribute is safe for every value of the parameter.
FREE = NAMED.replace("(circle c (r const@1)) (circle bd (r (* 2 q)))", "(circle c (r 1))")


def same_as(computed: str, plain: str) -> None:
    """Two sources have the same .mtpc: one computes the string that chooses the target, and the
    other is written with that string."""
    assert mtpc(NAMED + computed) == mtpc(NAMED + plain)


def refused(src: str, label: str) -> str:
    """The message of the compile error of a source, which cites the rule with this label."""
    with pytest.raises(CompileError) as e:
        accepted(NAMED + src)
    assert label in e.value.rules
    return str(e.value).split(": ", 1)[1].split("\n")[0]


def halves(target: str) -> str:
    """(. X 'ab') written as (. X (concat 'a' 'b'))."""
    whole, label = target[:-1].rsplit(" ", 1)
    text = label.strip("'")
    k = len(text) // 2
    return f"{whole} (concat '{text[:k]}' '{text[k:]}'))"


# Each writer, with W for its target.
REAL_WRITERS = [
    "(slider sl W (from 0) (to 1))",
    "(number-field nf W)",
    "(button b (move W (to 1)))",
    "(button b (move W (to 1) (duration 1)))",
    "(button b (in-order (move W (to 1) (duration 1)) (wait 1)))",
    "(button b (with-lag (move W (to 1) (duration 1)) (wait 1)))",
    "(movement mv W (to 1) (duration 1))",
    "(animation an () (move W (to 1))) (button b (an))",
    "(canvas v2 s (on-click a (move W (to 1))))",
    "(canvas v2 s (on-drag a (as p) (move W (to p.x) (duration 0))))",
    "(canvas v2 s (on-pointermove (as p) (move W (to p.x) (duration 0))))",
    "(canvas v2 s (on-ready (move W (to 1) (duration 1))))",
]
GUARDED = [
    "(slider sl W (from 0) (to 1) (<= W 1))",
    "(canvas v2 s (on-drag a (as p) (move W (to p.x) (duration 0)) (>= W 0)))",
]
ATTRIBUTES = ["(. g 'shift-x')", "(. a 'x')", "(. a 'r')"]
OTHER_TARGETS = [
    "(. pt 'x')",
    "(. (. g 0) 'r')",
    "(. (. g 'a') 'r')",
    "(. (. a 'pos') 'x')",
    "(. (name 'a') 'x')",
    "(. rr 'n')",
    "(. ln 'x')",
]


@rule("writable-targets")
class TestTargetsChosenByAKnownString:
    @pytest.mark.parametrize("writer", REAL_WRITERS)
    @pytest.mark.parametrize("target", ATTRIBUTES + OTHER_TARGETS)
    def test_a_writer_of_a_real(self, writer, target):
        same_as(writer.replace("W", halves(target)), writer.replace("W", target))

    @pytest.mark.parametrize("writer", GUARDED)
    @pytest.mark.parametrize("target", ATTRIBUTES)
    def test_a_writer_with_a_guard(self, writer, target):
        same_as(writer.replace("W", halves(target)), writer.replace("W", target))

    @pytest.mark.parametrize(
        "writer, target",
        [
            ("(toggle w W)", "(. rr 'b')"),
            ("(text-field w W)", "(. rr 't')"),
            ("(text-field w W)", "(. tx 'value')"),
            ("(select w W (opt 1) (opt 2))", "(. rr 'n')"),
            ("(multi-select w W (opt 0) (opt 1))", "(. rr 'l')"),
            ("(range-slider w W e.r (from 0) (to 1))", "(. rr 'n')"),
            ("(range-slider w e.r W (from 0) (to 1))", "(. rr 'n')"),
            ("(dial w W)", "(. rr 'd')"),
            ("(button b (move W (to 1)))", "(. g 'r')"),
            ("(slider w W (from 0) (to 1))", "(. g 'opacity')"),
            ("(button b (move W (to [1 1])))", "(. g 'shift')"),
            ("(button b (move W (to [1 1])))", "(. ln 'pos')"),
            ("(canvas v2 s (on-drag a (as p) (move W (to p) (duration 0))))", "(. a 'pos')"),
            ("(canvas v2 s (on-drag g (as p) (move W (to p) (duration 0))))", "(. g 'shift')"),
            (
                "(canvas v2 s (on-drag a (as p) (move W (to p) (duration 0)) (<= a.x 5)))",
                "(. a 'pos')",
            ),
        ],
    )
    def test_every_other_writer(self, writer, target):
        same_as(writer.replace("W", halves(target)), writer.replace("W", target))

    @pytest.mark.parametrize("writer", REAL_WRITERS + GUARDED)
    def test_a_const_variable(self, writer):
        same_as(writer.replace("W", "(. g f)"), writer.replace("W", "(. g 'shift-x')"))
        same_as(writer.replace("W", "(. a fx)"), writer.replace("W", "(. a 'x')"))

    @pytest.mark.parametrize("value, ok", [("const@'x'", True), ("'x'", False)])
    def test_a_field_of_a_record(self, value, ok):
        src = f"(record cfg (string w {value})) (slider sl (. a W) (from 0) (to 1))"
        if ok:
            same_as(src.replace("W", "cfg.w"), src.replace("W", "'x'"))
            same_as(src.replace("W", "(concat '' cfg.w)"), src.replace("W", "'x'"))
        else:
            refused(src.replace("W", "cfg.w"), "writable-targets")

    def test_a_let_name(self):
        same_as(
            "(let ((k 'shift-x')) (slider sl (. g k) (from 0) (to 1)))",
            "(let ((k 'shift-x')) (slider sl (. g 'shift-x') (from 0) (to 1)))",
        )
        same_as(
            "(slider sl (. a (let ((k 'x')) k)) (from 0) (to 1))",
            "(slider sl (. a 'x') (from 0) (to 1))",
        )

    @pytest.mark.parametrize("writer", REAL_WRITERS + GUARDED)
    @pytest.mark.parametrize(
        "computed, plain", [("(. c (concat 'r' ''))", "c.r"), ("(. bd fr)", "bd.r")]
    )
    def test_a_container_that_is_not_free(self, writer, computed, plain):
        one = refused(writer.replace("W", computed), "writable-targets")
        assert one == refused(writer.replace("W", plain), "writable-targets")

    @pytest.mark.parametrize("writer", REAL_WRITERS)
    @pytest.mark.parametrize(
        "target",
        [
            "(. a drawn)",
            "(. g (concat 'shift-' drawn))",
            "(. a (if pick 'x' 'y'))",
            "(. (. g drawn) 'r')",
            "(. rr drawn)",
            "(. pt drawn)",
        ],
    )
    def test_a_string_known_only_while_drawing(self, writer, target):
        message = refused(writer.replace("W", target), "writable-targets")
        assert "string known when compiling" in message

    def test_a_string_that_names_no_attribute(self):
        refused("(slider sl (. a (concat 'q' 'q')) (from 0) (to 1))", "form-types")

    def test_the_type_of_the_target(self):
        refused("(button b (move (. a (concat 'fi' 'll')) (to 1)))", "form-types")
        accepted(NAMED + "(button b (move (. a (concat 'fi' 'll')) (to #'red')))")
        refused(
            "(button b (move (. rr (concat '' 'b')) (to false) (duration 1)))",
            "discrete-targets",
        )

    def test_the_fixed_size_of_a_group(self):
        refused("(toggle t (. g (concat 'fixed-' 'size')))", "writable-targets")

    @pytest.mark.parametrize("key", ["(concat 'po' 's')", "(let ((n 'pos')) n)"])
    def test_the_pos_of_a_dragged_group(self, key):
        refused(
            f"(canvas v2 s (on-drag g (as p) (move (. g {key}) (to p) (duration 0))))",
            "drag-group-shift",
        )

    def test_a_font(self):
        refused("(font fo) (button b (move (. fo (concat 'si' 'ze')) (to 1)))", "records")

    @pytest.mark.parametrize("second, ok", [("a.x", False), ("a.y", True), ("a.pos", False)])
    def test_two_movements_at_once(self, second, ok):
        to = "[1 1]" if second == "a.pos" else "1"
        src = f"(button b (at-once (move (. a fx) (to 1)) (move {second} (to {to}))))"
        accepted(NAMED + src) if ok else refused(src, "movements-at-once")

    def test_the_x_of_a_point_at_once_with_its_y(self):
        src = "(button b (at-once (move (. pt fx) (to 1)) (move pt.{} (to 1))))"
        accepted(NAMED + src.format("y"))
        refused(src.format("x"), "movements-at-once")

    def test_guards(self):
        src = "(slider sl a.x (from 0) (to 1) (<= (. a {}) {}))"
        accepted(NAMED + src.format("fx", "1"))
        refused(src.format("fr", "1"), "writer-guards")
        refused(src.format("fx", "(+ 1 (. a fx))"), "writer-guards")

    def test_an_on_view_that_reads_its_target(self):
        src = "(canvas v2 s (on-view (move (. a fx) (to (+ 1 {})) (duration 1))))"
        accepted(NAMED + src.format("a.y"))
        refused(src.format("a.x"), "on-view-reads-no-target")
        refused(src.format("(. a fx)"), "on-view-reads-no-target")

    @pytest.mark.parametrize("label", ["drawn", "opacity"])
    def test_the_movement_of_an_on_show(self, label):
        src = (
            "(canvas v2 s (on-show bd (at-once (move bd.drawn (to 1) (duration 1))"
            " (move bd.opacity (to 1) (duration 0)) (move (. bd fr) (to 2) (duration 1)))))"
        )
        same_as(src.replace(f"bd.{label}", halves(f"(. bd '{label}')")), src.replace("fr", "'r'"))


def each_of(strings: str, body: str) -> str:
    return f"(foreach k {{{strings}}} {body})"


XY = "'x' 'y'"
A_SLIDER = "(slider @'w-{k}' (. a k) (from 0) (to 1))"


@rule("writable-targets")
class TestTargetsChosenByAForeachName:
    @pytest.mark.parametrize(
        "writer",
        [
            "(slider @'w-{k}' W (from 0) (to 1))",
            "(number-field @'w-{k}' W)",
            "(button @'w-{k}' (move W (to 1)))",
            "(button @'w-{k}' (move W (to 1) (duration 1)))",
        ],
    )
    @pytest.mark.parametrize(
        "computed, plain",
        [
            ("(. g (concat 'shift-' k))", "(. g 'shift-{}')"),
            ("(. a k)", "(. a '{}')"),
            ("(. pt k)", "(. pt '{}')"),
        ],
    )
    def test_a_writer_in_each_copy(self, writer, computed, plain):
        copies = [writer.replace("W", plain.format(x)).replace("@'w-{k}'", f"w-{x}") for x in "xy"]
        targets = written_to(mtpc(NAMED + " ".join(copies)))
        assert len(targets) == 2
        assert written_to(mtpc(NAMED + each_of(XY, writer.replace("W", computed)))) == targets

    @pytest.mark.parametrize("x", ["a k", "g (concat 'shift-' k)"])
    def test_a_guard_in_each_copy(self, x):
        src = f"(slider @'w-{{k}}' (. {x}) (from 0) (to 1) (<= (. {x}) 1))"
        d = mtpc(NAMED + each_of(XY, src))
        (one, two) = (o for o in d["objects"] if o["kind"] == "slider")
        for o in (one, two):
            assert [g["container"] for g in o["guards"]] == o["target"]
        assert one["target"] != two["target"]

    def test_a_member_chosen_by_the_name(self):
        src = "(foreach k {'a' 'e'} (slider @'w-{k}' (. (. g k) 'r') (from 0) (to 1)))"
        d = mtpc(NAMED + src)
        assert written_to(d) == [[d["names"]["a"], "r"], [d["names"]["e"], "r"]]

    def test_a_listener_in_each_copy(self):
        # One view holds one on-click for each source (Rule listener-signatures).
        listener = "(on-click (. g k) (move (. (. g k) 'x') (to 1)))"
        d = mtpc(NAMED + "(canvas v2 s " + each_of("'a' 'e'", listener) + ")")
        assert written_to(d) == [[d["names"]["a"], "x"], [d["names"]["e"], "x"]]

    @pytest.mark.parametrize("src", ["(button b {})", "(animation an () {}) (button b (an))"])
    def test_a_movement_group_with_a_foreach(self, src):
        moves = "(at-once " + each_of(XY, "(move (. {} k) (to 1))") + ")"
        d = mtpc(NAMED + src.replace("{}", moves.replace("{}", "a")))
        a = d["names"]["a"]
        assert written_to(d) == [[a, "x"], [a, "y"]]
        if "animation" in src:
            moves = moves.replace("'y'", "'r'").replace("{}", "c")
            refused(src.replace("{}", moves), "writable-targets")

    def test_a_let_name_that_reads_the_foreach_name(self):
        src = "(let ((n (concat 'shift-' k))) (slider @'w-{k}' (. g n) (from 0) (to 1)))"
        plain = "(slider @'w-{k}' (. g (concat 'shift-' k)) (from 0) (to 1))"
        targets = written_to(mtpc(NAMED + each_of(XY, plain)))
        assert written_to(mtpc(NAMED + each_of(XY, src))) == targets

    def test_an_index_that_a_foreach_counts(self):
        key = "(if (= i 0) 'shift-x' 'rotate')"
        d = mtpc(NAMED + f"(foreach i 2 (slider @'w-{{i}}' (. g {key}) (from 0) (to 1)))")
        plain = "(slider w g.shift-x (from 0) (to 1)) (slider w2 g.rotate (from 0) (to 1))"
        assert written_to(d) == written_to(mtpc(NAMED + plain))

    @pytest.mark.parametrize("shapes", ["{a e}", "g.members"])
    def test_the_name_of_a_shape(self, shapes):
        fields = "(record by (real a 1) (real e 2)) "
        src = f"(foreach p {shapes} (button @'w-{{p.name}}' (move (. by p.name) (to 1))))"
        plain = "(button w (move by.a (to 1))) (button w2 (move by.e (to 1)))"
        targets = written_to(mtpc(NAMED + fields + plain))
        assert written_to(mtpc(NAMED + fields + src)) == targets

    def test_a_string_computed_from_the_name_of_a_shape(self):
        fields = "(record by (real a 1) (real e 2)) "
        key = "(if (= p.name 'a') 'e' 'a')"
        d = mtpc(
            NAMED
            + fields
            + f"(canvas v2 s (foreach p g.members (on-click p (move (. by {key}) (to 1)))))"
        )
        plain = "(button w (move by.e (to 1))) (button w2 (move by.a (to 1)))"
        assert written_to(d) == written_to(mtpc(NAMED + fields + plain))

    def test_an_on_view_whose_movement_group_has_a_foreach(self):
        src = (
            "(canvas v2 s (on-view (at-once (foreach k {'x' 'y'}"
            " (move (. a k) (to (+ 1 (. a %s))) (duration 1))))))"
        )
        accepted(NAMED + src % "(if (= k 'x') 'y' 'x')")
        refused(src % "k", "on-view-reads-no-target")

    def test_a_copy_whose_target_is_not_free(self):
        src = A_SLIDER.replace("a k", "c k")
        accepted(NAMED + each_of(XY, src))
        refused(each_of("'x' 'r'", src), "writable-targets")

    def test_a_copy_whose_target_is_no_attribute(self):
        refused(each_of("'x' 'qq'", A_SLIDER), "form-types")

    def test_each_copy_writes_a_value_of_the_type_of_its_own_target(self):
        src = "(button @'w-{k}' (move (. a k) (to %s)))"
        refused(each_of("'r' 'fill'", src % "1"), "form-types")
        accepted(NAMED + each_of("'r' 'fill'", src % "(. e k)"))
        refused(each_of("'x' 'fill'", A_SLIDER), "form-types")

    def test_the_strings_of_a_list_known_only_while_drawing(self):
        listener = each_of("drawn 'y'", "(on-click a (move (. a k) (to 1)))")
        refused(f"(canvas v2 s {listener})", "writable-targets")

    def test_two_movements_at_once_in_one_copy(self):
        src = "(button @'w-{k}' (at-once (move (. a k) (to 1)) (move (. a %s) (to 1))))"
        accepted(NAMED + each_of(XY, src % "(if (= k 'x') 'y' 'x')"))
        refused(each_of(XY, src % "(if (= k 'x') 'y' 'y')"), "movements-at-once")

    def test_the_guards_of_one_copy(self):
        src = "(slider @'w-{k}' (. a k) (from 0) (to 1) (<= (. a %s) 1))"
        accepted(NAMED + each_of(XY, src % "k"))
        refused(each_of(XY, src % "(if (= k 'x') 'y' 'x')"), "writer-guards")

    def test_the_limit_of_a_guard_in_one_copy(self):
        src = "(slider @'w-{k}' a.x (from 0) (to 1) (<= a.x (. a k)))"
        accepted(NAMED + each_of("'y' 'r'", src))
        refused(each_of("'y' 'x'", src), "writer-guards")

    def test_a_shape_of_a_foreach_and_a_computed_label(self):
        src = "(foreach p g.members (button @'w-{p.name}' (move (. p %s) (to 1))))"
        assert mtpc(NAMED + src % "(concat 'r' '')") == mtpc(NAMED + src % "'r'")
        bound = src.replace("g.members", "{a c}")
        refused(bound % "(concat 'r' '')", "writable-targets")


@rule("writable-targets")
class TestTargetsChosenByAParameterOfAnAnimation:
    ONE = "(animation an (((string (one-of 'x' 'r')) k)) (move (. {} k) (to 1))) "
    DRAWN = "((string (one-of 'x' 'r')) o 'x') "

    def test_the_string_is_the_argument(self):
        d = mtpc(NAMED + self.ONE.format("a") + "(button b (an 'x')) (button b2 (an fr))")
        a = d["names"]["a"]
        assert written_to(d) == [[a, "x"], [a, "r"]]

    def test_the_default_of_the_parameter(self):
        src = self.ONE.format("a").replace(" k))", " k 'x'))")
        d = mtpc(NAMED + src + "(button b (an))")
        assert written_to(d) == [[d["names"]["a"], "x"]]

    def test_a_shape_and_a_string(self):
        src = (
            "(animation an ((circle w) ((string (one-of 'x' 'r')) k)) (move (. w k) (to 1)))"
            " (button b (an {} {}))"
        )
        d = mtpc(FREE + src.format("a", "'r'"))
        assert written_to(d) == [[d["names"]["a"], "r"]]
        accepted(FREE + src.format("c", "'x'"))
        # The body is checked once, for every circle and every string (Rule
        # check-bodies-once), and the r of c is const in NAMED.
        refused(src.format("c", "'x'"), "writable-targets")
        refused(src.format("a", "'x'"), "writable-targets")

    def test_a_computed_label_of_a_shape_that_is_a_parameter(self):
        src = "(animation an ((circle w)) (move (. w %s) (to 1))) (button b (an {}))"
        computed = (src % "(concat 'r' '')").format("a")
        assert mtpc(FREE + computed) == mtpc(FREE + (src % "'r'").format("a"))
        refused(computed, "writable-targets")

    @pytest.mark.parametrize("use", ["(an {})", "(in-order (an {}) (wait 1))"])
    def test_an_argument_whose_attribute_is_not_free(self, use):
        src = self.ONE.format("c") + f"(button b {use})"
        accepted(FREE + src.format("'r'"))
        # k may be 'r', and the r of c is const in NAMED, whatever the argument.
        refused(src.format("'x'"), "writable-targets")
        refused(src.format("'r'"), "writable-targets")
        accepted(NAMED + src.format("'x'").replace("(one-of 'x' 'r')", "(one-of 'x')"))

    def test_an_argument_known_only_while_drawing(self):
        src = self.DRAWN + self.ONE.format("a") + "(button b (an o))"
        assert "known when compiling" in refused(src, "writable-targets")

    def test_an_animation_used_in_the_body_of_another(self):
        src = self.ONE.format("c") + (
            "(animation two (((string (one-of 'x' 'r')) j)) (in-order (an j) (wait 1)))"
            " (button b (two {}))"
        )
        accepted(FREE + src.format("'r'"))
        refused(src.format("'x'"), "writable-targets")
        refused(self.DRAWN + src.format("o"), "writable-targets")

    def test_an_argument_that_is_a_foreach_name(self):
        src = (
            "(list[(string (one-of 'x' 'r'))] ks const@{S}) "
            + self.ONE.format("c")
            + "(foreach k ks (button @'w-{k}' (an k)))"
        )
        d = mtpc(FREE + src.replace("S", "'x'"))
        assert written_to(d) == [[d["names"]["c"], "x"]]
        refused(src.replace("S", "'x'"), "writable-targets")

    def test_a_parameter_that_may_be_any_string(self):
        refused(
            "(animation an ((string k)) (move (. a k) (to 1))) (button b (an 'x'))",
            "check-bodies-once",
        )


def refused_alone(src: str, label: str) -> None:
    """The source, with no other declarations, is a compile error that cites the rule."""
    with pytest.raises(CompileError) as e:
        accepted(src)
    assert label in e.value.rules


@rule("writable-targets")
class TestMovementsInAForeachOfAMovementGroup:
    @pytest.mark.parametrize("group", ["at-once", "in-order", "with-lag"])
    @pytest.mark.parametrize("value", ["(* 2 w)", "const@3"])
    def test_a_variable_that_is_not_free(self, group, value):
        src = f"(real w 1) (real x {value}) (button b ({group} (foreach i 2 (move x (to i)))))"
        refused_alone(src, "writable-targets")

    @pytest.mark.parametrize("group", ["at-once", "in-order", "with-lag"])
    def test_a_const_attribute(self, group):
        src = (
            "(scene s (group g (circle a (r 1)) (circle d (r const@2)))) (canvas v s)"
            f" (button b ({group} (foreach i 2 (move d.r (to 1)))))"
        )
        refused_alone(src, "writable-targets")

    @pytest.mark.parametrize("shapes", ["{a d}", "g.members"])
    def test_a_shape_that_the_foreach_runs_over(self, shapes):
        src = (
            "(scene s (group g (circle a (r 1)) (circle d (r R)))) (canvas v s)"
            f" (button b (at-once (foreach p {shapes} (move p.r (to 1)))))"
        )
        accepted(src.replace("R", "2"))
        refused_alone(src.replace("R", "const@2"), "writable-targets")

    def test_a_foreach_in_a_foreach(self):
        src = (
            "(real x X) (button b (in-order (foreach i 2 (at-once (foreach j 2"
            " (in-order (move x (to i))))))))"
        )
        refused_alone(src.replace("X", "const@1"), "writable-targets")

    def test_a_free_variable(self):
        accepted("(real x 1) (button b (in-order (foreach i 2 (move x (to i)))))")

    def test_a_guard(self):
        accepted(
            "(real x 1) (scene s (circle c (r 1)))"
            " (canvas v s (on-click c (in-order (foreach i 2 (move x (to i)))) (<= x 1)))"
        )

    def test_a_name_built_from_the_foreach_name(self):
        src = (
            "(foreach i 2 (real @'v-{i}' V))"
            " (button b (at-once (foreach i 2 (move @'v-{i}' (to 1)))))"
        )
        d = mtpc(src.replace("V", "0"))
        assert written_to(d) == [[d["names"][f"v-{i}"], None] for i in (0, 1)]
        refused_alone(src.replace("V", "const@0"), "writable-targets")


@rule("writable-targets")
class TestAttributesOfShapesOfAMotif:
    SPREAD = "(color z #'red') (motif m () (circle c FILL) (rect e)) (scene s (m d)) "

    def test_a_spread_over_the_shapes_of_the_body(self):
        accepted(self.SPREAD.replace("FILL", "") + button("d.fill", "#'blue'"))
        for fill in ("(fill z)", "(fill const@#'red')"):
            src = self.SPREAD.replace("FILL", fill)
            refused_alone(src + button("d.fill", "#'blue'"), "writable-targets")
            accepted(src + button("d.stroke", "#'blue'"))

    def test_a_spread_over_a_motif_in_the_body_of_a_motif(self):
        src = (
            "(color z #'red') (motif m () (circle c (fill z))) (motif n () (m inner) (rect e))"
            " (scene s (n d)) "
        )
        refused_alone(src + button("d.fill", "#'blue'"), "writable-targets")
        accepted(src + button("d.opacity", "1"))

    def test_a_spread_over_a_group_that_holds_a_shape_of_a_motif(self):
        src = (
            "(color z #'red') (motif m () (circle c (fill FILL)))"
            " (scene s (group g (m d) (circle e))) "
        )
        accepted(src.replace("FILL", "#'red'") + button("g.fill", "#'blue'"))
        refused_alone(src.replace("FILL", "z") + button("g.fill", "#'blue'"), "writable-targets")

    @pytest.mark.parametrize("given", ["(k 4)", "(k const@4)", ""])
    def test_a_const_parameter(self, given):
        src = (
            f"(motif m (((real (>= 0)) k const@1)) (circle c (r k))) (scene s (m d {given}))"
            " (slider sl d.k (from 0) (to 2))"
        )
        refused_alone(src, "writable-targets")

    @pytest.mark.parametrize("label", ["j", "k"])
    @pytest.mark.parametrize("given", [True, False])
    def test_a_const_parameter_of_a_variant_of_a_motif(self, label, given):
        src = (
            "(motif m (((real (>= 0)) k const@1)) (circle c (r k)))"
            " (variant w (((real (>= 0)) j const@1)) (m_ (x j)))"
            f" (scene s (w d {f'({label} 4)' if given else ''})) "
        )
        refused_alone(src + button(f"d.{label}"), "writable-targets")


@rule("writable-targets")
class TestAPosWrittenWithConst:
    @pytest.mark.parametrize("p", ["const@[1 2]", "const@p"])
    @pytest.mark.parametrize("target, to", [("w.x", "2"), ("w.y", "2"), ("w.pos", "[2 2]")])
    def test_the_x_and_the_y_are_const(self, p, target, to):
        src = f"(point p const@[1 2]) (scene s (circle w (r 1) (pos {p}))) "
        compile_error(src + button(target, to))


@rule("writable-targets")
class TestTargetsChosenWhileDrawing:
    SHAPES = "(bool t T) (scene s (circle b (r 1)) (circle d (r 1))) "

    @pytest.mark.parametrize(
        "writer", ["(button q (move W (to 2)))", "(slider q W (from 0) (to 2))"]
    )
    def test_a_shape_chosen_by_an_if(self, writer):
        src = self.SHAPES + writer.replace("W", "(. (if t b d) 'r')")
        refused_alone(src.replace("T", "true"), "writable-targets")
        accepted(src.replace("T", "const@true"))

    def test_a_let_name_whose_value_is_an_if(self):
        src = self.SHAPES + "(let ((e (if t b d))) (button q (move e.r (to 2))))"
        refused_alone(src.replace("T", "true"), "writable-targets")
        accepted(src.replace("T", "const@true"))

    MAYBE = "(bool on true) (scene s (circle|none b (r 1)) (exists-when b on) (circle d (r 1))) "

    @pytest.mark.parametrize(
        "writer", ["(button q (move W (to 2)))", "(slider q W (from 0) (to 2))"]
    )
    def test_an_or_whose_first_shape_may_be_none(self, writer):
        # Whether b exists is known only while drawing, so the or? chooses its shape then.
        refused_alone(self.MAYBE + writer.replace("W", "(. (or? b d) 'r')"), "writable-targets")
        src = self.MAYBE + "(let ((e (or? b d))) (button q (move e.r (to 2))))"
        refused_alone(src, "writable-targets")

    def test_an_if_known_when_compiling_whose_shape_may_be_none(self):
        d = mtpc(self.MAYBE + "(slider q (. (if true b d) 'r') (from 0) (to 2))")
        (slider,) = [o for o in d["objects"] if o["kind"] == "slider"]
        (b,) = [i for i, o in enumerate(d["objects"]) if o.get("name") == "b"]
        assert slider["target"] == [[b, "r"]]


@rule("writable-targets")
class TestComputedIndices:
    LIST = "(list[real] xs (length 3) {0 1 2}) (int n 1 (>= 0) (<= 2)) "

    @pytest.mark.parametrize("index", ["(+ 0 1)", "(- 1)", "(- 2 1)"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move W (to 1)))", "(slider sl W (from 0) (to 1))"]
    )
    def test_an_item_of_a_list(self, index, writer):
        accepted(self.LIST + writer.replace("W", f"xs[{index}]"))
        refused_alone(self.LIST + writer.replace("W", "xs[n]"), "writable-targets")

    def test_an_item_chosen_by_the_name_of_a_foreach(self):
        accepted(self.LIST + "(foreach i 2 (button @'b-{i}' (move xs[i] (to 1))))")
        accepted(self.LIST + "(button b (in-order (foreach i 2 (move xs[(+ i 1)] (to 1)))))")

    @pytest.mark.parametrize("index, name", [("(- 1 1)", "a"), ("(- 1)", "e"), ("-1", "e")])
    def test_a_member_of_a_group(self, index, name):
        src = "(int n 0 (>= 0) (<= 1)) (scene s (group g (circle a (r 1)) (circle e (r 1)))) "
        d = mtpc(src + button(f"g[{index}].r"))
        assert written_to(d) == [[d["names"][name], "r"]]
        refused_alone(src + button("g[(- 1 n)].r"), "writable-targets")


@rule("writable-targets")
class TestOnShowAndOnHideOfAConstAttribute:
    @pytest.mark.parametrize("kind, to", [("on-show", "1"), ("on-hide", "0")])
    @pytest.mark.parametrize("r, opacity", [("X", "1"), ("1", "X")])
    def test_a_const_attribute(self, kind, to, r, opacity):
        src = (
            f"(real k 1 (>= 0) (<= 1)) (scene s (circle c (r {r}) (opacity {opacity})))"
            f" (canvas v s ({kind} c (at-once (move c.drawn (to {to})) (move c.opacity (to {to}))"
            " (move c.r (to 2)))))"
        )
        accepted(src.replace("X", "k"))
        refused_alone(src.replace("X", "const@1"), "writable-targets")

    def test_an_animation_used_in_an_on_show(self):
        src = (
            "(scene s (circle c (r R))) (animation go ((circle w)) (at-once"
            " (move w.drawn (to 1)) (move w.opacity (to 1)) (move w.r (to 2))))"
            " (canvas v s (on-show c (go c)))"
        )
        accepted(src.replace("R", "1"))
        refused_alone(src.replace("R", "const@1"), "writable-targets")


@rule("writable-targets")
class TestFieldsOfARecord:
    RECORD = "(real w 1) (record rr (real m V) (real n 1) (record in (real z V))) "

    @pytest.mark.parametrize("target", ["rr.m", "rr.in.z", "(. rr 'm')", "(. rr (concat 'm' ''))"])
    @pytest.mark.parametrize(
        "writer", ["(button b (move W (to 1)))", "(slider sl W (from 0) (to 1))"]
    )
    def test_a_field(self, target, writer):
        src = self.RECORD + writer.replace("W", target)
        accepted(src.replace("V", "1"))
        refused_alone(src.replace("V", "const@1"), "writable-targets")
        refused_alone(src.replace("V", "(* 2 w)"), "writable-targets")

    def test_another_field_of_a_record_with_a_const_field(self):
        accepted(self.RECORD.replace("V", "const@1") + button("rr.n"))

    def test_the_x_of_a_point(self):
        src = "(record rr (point p V)) " + button("rr.p.x")
        accepted(src.replace("V", "[0 0]"))
        refused_alone(src.replace("V", "const@[0 0]"), "writable-targets")

    def test_an_item_of_a_list(self):
        src = "(record rr (list[real] xs (length 2) V)) " + button("rr.xs[0]")
        accepted(src.replace("V", "{1 2}"))
        refused_alone(src.replace("V", "const@{1 2}"), "writable-targets")


@rule("writable-targets")
class TestWritersNamedByAShape:
    """The name of a shape is known when compiling, so a writer may have a name built from it."""

    SHAPES = "(scene s (group g (circle a (r 1)) (circle e (r 1)))) (canvas v s) "

    @pytest.mark.parametrize("over", ["{a e}", "g.members"])
    @pytest.mark.parametrize("writer", ["(slider N p.r (from 0) (to 1))", "(number-field N p.r)"])
    def test_the_target_and_the_name_of_a_control(self, over, writer):
        src = f"(foreach p {over} {writer.replace('N', "@'w-{p.name}'")})"
        d = mtpc(self.SHAPES + src)
        for shape in "ae":
            control = d["objects"][d["names"][f"w-{shape}"]]
            assert control["target"] == [[d["names"][shape], "r"]]

    def test_the_name_of_a_button(self):
        d = mtpc(self.SHAPES + "(foreach p {a e} (button @'w-{p.name}' (move p.r (to 1))))")
        assert {"w-a", "w-e"} <= set(d["names"])


@rule("expected-types")
class TestTheTypeOfEachCopyOfATarget:
    """The expected type of a written value is the type of the target in the same copy."""

    TWO = "(T q V) (color z #'red') "

    @pytest.mark.parametrize(
        "src",
        [
            "(foreach k {'q' 'z'} (button @'b-{k}' (move @'{k}' (to X))))",
            "(button b (at-once (foreach k {'q' 'z'} (move @'{k}' (to X)))))",
            "(animation an (((string (one-of 'q' 'z')) k)) (move @'{k}' (to X)))",
        ],
    )
    def test_a_variable(self, src):
        mixed = self.TWO.replace("T q V", "real q 1") + src
        same = self.TWO.replace("T q V", "color q #'blue'") + src
        refused_alone(mixed.replace("X", "1"), "form-types")
        refused_alone(mixed.replace("X", "#'blue'"), "form-types")
        accepted(mixed.replace("X", "@'{k}'"))
        accepted(same.replace("X", "#'blue'"))
        refused_alone(same.replace("X", "1"), "form-types")

    def test_an_attribute(self):
        src = (
            "(scene s (line q (to [1 1])) (arc z (r 1) (from 0) (to 90)))"
            " (foreach k {'q' 'z'} (button @'b-{k}' (move @'{k}'.from (to X))))"
        )
        refused_alone(src.replace("X", "0"), "form-types")
        refused_alone(src.replace("X", "[0 0]"), "form-types")
        accepted(src.replace("X", "@'{k}'.from"))

    def test_an_int_and_a_real(self):
        src = "(int q 1) (real z 1) (foreach k {'q' 'z'} (button @'b-{k}' (move @'{k}' (to X))))"
        accepted(src.replace("X", "2"))
        refused_alone(src.replace("X", "1.5"), "form-types")

    def test_one_variable_of_a_union_type(self):
        src = "(real|color q 1) (real|color z 1) "
        accepted(src + "(foreach k {'q' 'z'} (button @'b-{k}' (move @'{k}' (to 1))))")


@rule("form-types")
class TestTermsOfAFormula:
    """A formula has a term for each mark in its string, and no other."""

    @pytest.mark.parametrize("target", ["f.a.fill", "(. (. f 'a') 'fill')"])
    def test_a_movement_of_a_term(self, target):
        write = button(target, "#'red'")
        refused_alone("(formula f '$a b$') " + write, "form-types")
        refused_alone("(formula f $'\\term{b}{x}') " + write, "form-types")
        d = mtpc("(formula f $'\\term{a}{x}') " + write)
        assert written_to(d) == [[d["names"]["f.a"], "fill"]]

    def test_a_read_of_a_term(self):
        read = " (color|none c f.a.fill)"
        refused_alone("(formula f '$a b$')" + read, "form-types")
        accepted("(formula f $'\\term{a}{x}')" + read)
        accepted("(formula f (if true $'\\term{a}{x}' '')) " + read)
        refused_alone("(formula f (if true $'\\term{b}{x}' '')) " + read, "form-types")

    def test_the_other_parts_of_a_formula(self):
        src = "(formula f $'\\term{a}{x}' (doc 'd') (real q 1))"
        accepted(src + " (real v f.q) (string n f.name) (string t f.doc)")


COUNT = "(int n 2 (>= 0) (<= 4)) "
MAYBE_VARIABLES = "(foreach k n (T @'t-{k}' V))"
MAYBE_CIRCLES = "(scene s (foreach k n (circle @'c-{k}' (r free@1) (pointer-events free@true)))) "


@rule("what-a-name-means")
class TestTargetsThatMayBeNone:
    """A target means the container, and not a read of it, which may be none."""

    @pytest.mark.parametrize(
        "control",
        [
            "real 0:(slider q t-3 (from 0) (to 1))",
            "real 0:(number-field q t-3)",
            "angle 0:(dial q t-3)",
            "bool true:(toggle q t-3)",
            "string 'a':(text-field q t-3)",
            "string 'a':(select q t-3 (opt 'a') (opt 'b'))",
            "list[string] {'a'}:(multi-select q t-3 (opt 'a') (opt 'b'))",
        ],
    )
    @pytest.mark.parametrize("name", ["t-3", "@'t-{3}'", "(name 't-3')"])
    def test_a_variable_of_a_copy(self, control, name):
        declared, written = control.split(":", 1)
        t, v = declared.split(" ")
        copies = MAYBE_VARIABLES.replace("T", t).replace("V", v)
        d = mtpc(COUNT + copies + written.replace("t-3", name))
        assert written_to(d) == [[d["names"]["t-3"], None]]

    def test_a_range_slider(self):
        copies = "(foreach k n (real @'t-{k}' 0) (real @'u-{k}' 1)) "
        d = mtpc(COUNT + copies + "(range-slider q t-3 u-3 (from 0) (to 1))")
        (q,) = [o for o in d["objects"] if o["kind"] == "range-slider"]
        assert q["low"] == [[d["names"]["t-3"], None]]
        assert q["high"] == [[d["names"]["u-3"], None]]

    def test_a_movement(self):
        d = mtpc(COUNT + MAYBE_VARIABLES.replace("T", "real").replace("V", "0") + button("t-3"))
        assert written_to(d) == [[d["names"]["t-3"], None]]

    def test_a_control_of_each_copy(self):
        copies = MAYBE_VARIABLES.replace("T", "bool").replace("V", "true")
        d = mtpc(COUNT + copies + " (foreach k n (toggle @'q-{k}' @'t-{k}'))")
        assert written_to(d) == [[d["names"][f"t-{k}"], None] for k in range(4)]

    @pytest.mark.parametrize(
        ("control", "attr"),
        [
            ("(slider q c-3.r (from 0) (to 1))", "r"),
            ("(slider q s.c-3.r (from 0) (to 1))", "r"),
            ("(slider q c-3.x (from 0) (to 1))", "x"),
            ("(slider q c-3.pos.x (from 0) (to 1))", "x"),
            ("(slider q c-3.pos[1] (from 0) (to 1))", "y"),
            ("(toggle q c-3.pointer-events)", "pointer-events"),
        ],
    )
    def test_an_attribute_of_a_copy(self, control, attr):
        d = mtpc(COUNT + MAYBE_CIRCLES + control)
        assert written_to(d) == [[d["names"]["c-3"], attr]]

    def test_an_attribute_of_a_shape_with_an_exists_when(self):
        scene = "(bool on true) (scene s (circle|none c (r free@1)) (exists-when c on)) "
        d = mtpc(scene + "(slider q c.r (from 0) (to 1))")
        assert written_to(d) == [[d["names"]["c"], "r"]]

    def test_a_shape_declared_with_a_motif(self):
        motif = "(motif m ((angle w 1)) (circle c (r free@1))) "
        scene = "(scene s (foreach k n (m @'c-{k}'))) "
        d = mtpc(COUNT + motif + scene + "(dial q c-3.w) (slider z c-3.c.r (from 0) (to 1))")
        assert written_to(d) == [[d["names"]["c-3"], "w"], [d["names"]["c-3.c"], "r"]]

    @pytest.mark.parametrize(
        "src",
        [
            "(real|none w 1) (slider q w (from 0) (to 1))",
            "(bool|none w true) (toggle q w)",
            "(angle|none w 0) (dial q w)",
            COUNT + MAYBE_CIRCLES + "(text-field q c-3.fill)",
            COUNT + MAYBE_CIRCLES + "(slider q c-3.pointer-events (from 0) (to 1))",
            COUNT + MAYBE_CIRCLES + "(dial q c-3.r)",
            COUNT
            + MAYBE_VARIABLES.replace("T", "string").replace("V", "'a'")
            + "(select q t-3 (opt none))",
        ],
    )
    def test_a_container_of_another_type(self, src):
        compile_error(src)


W = "(color w #'blue') (string u 'z') "


def formula(body: str) -> str:
    return f"{W}(formula f $'\\term{{a}}{{x}} \\term{{c}}{{y}}' {body}) "


@rule("writable-targets")
class TestTheAttributesOfATerm:
    FILLED = ["const@#'red'", "w", "(if true w #'red')"]

    @pytest.mark.parametrize("value", FILLED)
    @pytest.mark.parametrize(
        "write",
        [
            button("f.a.fill", "#'red'"),
            button("(. (. f 'a') 'fill')", "#'red'"),
            "(select q f.a.fill (opt #'red'))",
            "(display d f (on-click f.a (move f.a.fill (to #'red'))))",
            "(display d f (let ((t f.a)) (on-click t (move t.fill (to #'red')))))",
            "(animation an ((term t)) (move t.fill (to #'red'))) (button b (an f.a))",
        ],
    )
    def test_a_bound_or_const_attribute(self, write, value):
        compile_error(formula(f"(term a (fill {value}))") + write)
        accepted(formula(f"(term c (fill {value}))") + write)
        accepted(formula("(term a (fill #'blue'))") + write)
        accepted(formula("(term a (fill free@w))") + write)
        accepted(formula("") + write)

    @pytest.mark.parametrize("value", FILLED)
    def test_a_default_of_the_formula(self, value):
        write = button("f.a.fill", "#'red'")
        defaults = f"(defaults (fill {value}))"
        compile_error(formula(defaults) + write)
        compile_error(formula(defaults + " (term a (opacity 1))") + write)
        accepted(formula(defaults + " (term a (fill #'blue'))") + write)

    def test_a_copy_with_like(self):
        write = button("f.c.fill", "#'red'")
        compile_error(formula("(term a (fill const@#'red')) (term c (like a))") + write)

    def test_the_string_of_a_term(self):
        write = button("f.a.tex", "'q'")
        compile_error(formula("(term a u)") + write)
        compile_error(formula("(term a const@'z')") + write)
        accepted(formula("(term a 'z')") + write)
        accepted(formula("") + write)

    def test_a_term_in_a_let_or_a_foreach(self):
        write = button("f.a.fill", "#'red'")
        compile_error(formula("(let ((k w)) (term a (fill k)))") + write)
        compile_error(formula("(let ((k 1)) (term a (fill const@#'red')))") + write)

    def test_a_formula_of_a_foreach(self):
        src = "(foreach k 2 (formula @'f-{k}' $'\\term{a}{x}' (term a (fill V)))) "
        compile_error(src.replace("V", "const@#'red'") + button("f-0.a.fill", "#'red'"))
        accepted(src.replace("V", "#'red'") + button("f-0.a.fill", "#'red'"))


@rule("form-types")
class TestAMovementWrittenInAForeachOverSeveralKinds:
    """The value that a movement writes is of the type of its target in each copy."""

    TWO = "(scene s (group g (line l (to [1 1])) (arc z (r 1) (from 0) (to 90)))) "
    SAME = "(scene s (group g (line l (to [1 1])) (line z (to [2 1])))) "

    @pytest.mark.parametrize(
        ("src", "own"),
        [
            ("(foreach p {g.l g.z} (button @'b-{p.name}' (move p.from (to X))))", "p.from"),
            ("(foreach p g.members (button @'b-{p.name}' (move p.from (to X))))", "p.from"),
            ("(foreach i 2 (button @'b-{i}' (move g[i].from (to X))))", "g[i].from"),
            ("(canvas v s (foreach p g.members (on-click p (move p.from (to X)))))", "p.from"),
            ("(button b (at-once (foreach p g.members (move p.from (to X)))))", "p.from"),
        ],
    )
    def test_each_copy(self, src, own):
        refused_alone(self.TWO + src.replace("X", "[0 0]"), "form-types")
        refused_alone(self.TWO + src.replace("X", "0"), "form-types")
        accepted(self.TWO + src.replace("X", own))
        accepted(self.SAME + src.replace("X", "[0 0]"))
        refused_alone(self.SAME + src.replace("X", "0"), "form-types")

    def test_kinds_whose_attribute_has_one_type(self):
        scene = "(scene s (group g (circle l (r 1)) (arc z (r 1) (from 0) (to 90)))) "
        accepted(scene + "(foreach p g.members (button @'b-{p.name}' (move p.r (to 2))))")

    def test_a_name_of_another_foreach_in_the_to(self):
        src = "(foreach k 2 (point @'q-{k}' [k 0])) (foreach k 2 (foreach p g.members"
        src += " (button @'b-{k}-{p.name}' (move p.from (to @'q-{k}')))))"
        accepted(self.SAME + src)
        refused_alone(self.TWO + src, "form-types")


@rule("writable-targets")
class TestAnOrAsTheShapeOfATarget:
    @pytest.mark.parametrize("shape", ["(or? e d)", "(or? none e)", "(or? e d d)"])
    def test_the_shape_that_it_results_in_is_free(self, shape):
        scene = "(real w 1 (>= 0)) (scene s (circle e (r V)) (circle d (r 1))) "
        write = button(f"(. {shape} 'r')")
        compile_error(scene.replace("V", "w") + write)
        compile_error(scene.replace("V", "const@1") + write)
        d = mtpc(scene.replace("V", "1") + write)
        assert written_to(d) == [[d["names"]["e"], "r"]]

    def test_a_shape_that_is_not_the_result_is_not_written(self):
        scene = "(real w 1 (>= 0)) (scene s (circle e (r 1)) (circle d (r w))) "
        accepted(scene + button("(. (or? e d) 'r')"))


@rule("writable-targets")
class TestOneItemOfAListOrAPoint:
    """A target that is one item of a list or of a point is written as the variable or the
    attribute that holds it, with the index of the item added."""

    def test_an_item_of_a_list_with_a_slider(self):
        d = mtpc("((list[real] (length 2)) l {1 2}) (slider sl l[0] (from 0) (to 5))")
        assert written_to(d) == [[d["names"]["l"], None, 0]]

    def test_an_item_of_a_list_with_a_movement(self):
        d = mtpc("(list[real] v {1 2 3}) (button b (move v[1] (to 7) (duration 1)))")
        assert written_to(d) == [[d["names"]["v"], None, 1]]

    def test_an_item_counted_from_the_end(self):
        d = mtpc("(list[real] v {1 2 3}) " + button("v[-1]"))
        assert written_to(d) == [[d["names"]["v"], None, -1]]

    @pytest.mark.parametrize("part, index", [(".x", "x"), ("[0]", "x"), (".y", "y"), ("[1]", "y")])
    def test_an_end_of_a_line_with_a_slider(self, part, index):
        d = mtpc(
            f"(scene s (line ln (from [0 0]) (to [1 1]))) (slider sl ln.from{part} (from 0) (to 1))"
        )
        assert written_to(d) == [[d["names"]["ln"], "from", index]]

    def test_an_end_of_a_line_with_a_movement(self):
        d = mtpc("(scene s (line ln (from [0 0]) (to [1 1]))) " + button("ln.from.x", "1"))
        assert written_to(d) == [[d["names"]["ln"], "from", "x"]]

    @pytest.mark.parametrize("part, index", [(".x", "x"), ("[1]", "y")])
    def test_a_point_variable(self, part, index):
        d = mtpc(f"(point p [0 0]) (slider sl p{part} (from 0) (to 1))")
        assert written_to(d) == [[d["names"]["p"], None, index]]

    def test_an_item_of_a_field_of_a_record(self):
        d = mtpc(
            "(record rr (list[real] xs (length 2) {1 2}) (point p [0 0])) "
            "(slider sl rr.xs[1] (from 0) (to 1)) " + button("rr.p.y")
        )
        xs, p = written_to(d)
        assert xs == [d["names"]["rr"], "xs", 1] and p == [d["names"]["rr"], "p", "y"]

    @pytest.mark.parametrize("part", [".x", "[1]"])
    def test_an_end_of_a_line_that_is_bound(self, part):
        src = "(real k 0) (scene s (line ln (from F) (to [1 1]))) "
        accepted(src.replace("F", "[0 0]") + button(f"ln.from{part}", "1"))
        refused_alone(src.replace("F", "[k 0]") + button(f"ln.from{part}", "1"), "writable-targets")
        refused_alone(
            src.replace("F", "const@[0 0]") + button(f"ln.from{part}", "1"), "writable-targets"
        )

    def test_an_item_of_the_points_of_a_polyline_that_are_bound(self):
        src = "(real k 0) (scene s (polyline pl (points {P [1 1]}))) "
        write = button("pl.points[1]", "[2 2]")
        accepted(src.replace("P", "[0 0]") + write)
        refused_alone(src.replace("P", "[k 0]") + write, "writable-targets")

    def test_the_x_or_the_y_of_an_item_of_a_list_of_points(self):
        d = mtpc(
            "((list[point] (length 2)) ps {[0 0] [1 1]}) (slider sl ps[1][0] (from 0) (to 1)) "
            + button("ps[0].y")
        )
        ps = d["names"]["ps"]
        assert written_to(d) == [[ps, None, 1, "x"], [ps, None, 0, "y"]]

    @pytest.mark.parametrize(
        "writer",
        [
            "(slider sl v[0] (from 0) (to 5))",
            "(number-field nf v[1])",
            "(button b (move v[0] (to 4) (duration 1)))",
        ],
    )
    def test_an_item_of_a_list_whose_length_may_change(self, writer):
        # A target means the container, and the page makes no write when the list has no such
        # item, so the item is not checked as a value that may be none.
        d = mtpc("(list[real] v {1 2 3}) " + writer)
        assert written_to(d)[0][:2] == [d["names"]["v"], None]

    def test_a_value_of_another_type_for_an_item(self):
        refused_alone("(list[real] v {1 2 3}) (text-field tf v[0])", "form-types")


@rule("writable-targets")
class TestAValueAsATarget:
    @pytest.mark.parametrize(
        "writer",
        [
            "(button b (move 3 (to 1)))",
            "(button b (jump 3 1))",
            "(slider b 3 (from 0) (to 1))",
            "(button b (jump (+ k 1) 1))",
        ],
    )
    def test_a_target_is_a_name(self, writer):
        compile_error(f"(real k 0) {writer}")
