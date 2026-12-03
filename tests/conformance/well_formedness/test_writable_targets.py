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

    @pytest.mark.parametrize("k", [0, 1])
    def test_two_movements_at_once(self, k):
        src = REALS.format(0) + (
            "(button b (at-once (move @'v-{0}' (to 1)) (move @'v-{%d}' (to 2))))" % k
        )
        compile_error(src) if k == 0 else accepted(src)
