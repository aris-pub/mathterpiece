"""Conformance tests of the rule writer-guards (docs/spec/well-formedness.md)."""

from ._shared import (
    CompileError,
    accepted,
    compile_error,
    examples,
    given,
    mtpc,
    obj,
    pytest,
    rejected,
    rule,
    st,
)

GUARD_OPS = ["<", "<=", ">", ">="]

OTHER_OPS = ["=", "!=", "and", "or", "+", "min"]


def drag(*guards: str, before: str = "") -> str:
    return (
        f"{before}(scene s (circle c (r 1)) (circle d (r 1) (x 3)))"
        f" (canvas v s (on-drag c c.pos {' '.join(guards)}))"
    )


def button(guard: str, before: str = "(real k 0) ") -> str:
    return f"{before}(button b (move k (to 3) (duration 1)) {guard})"


@rule("writer-guards")
class TestGuardForms:
    @examples(20)
    @given(st.sampled_from(GUARD_OPS), st.sampled_from(["c.x", "c.y"]), st.integers(-9, 9))
    def test_a_comparison_of_a_written_container_with_a_limit(self, op, target, limit):
        accepted(drag(f"({op} {target} {limit})"))

    def test_several_guards_on_the_x_and_the_y(self):
        accepted(drag("(<= c.x 5)", "(>= c.y 0)"))

    @pytest.mark.parametrize("target", ["c.pos.x", "c.pos[0]", "c.pos.y", "c.pos[1]"])
    def test_a_part_of_the_pos_is_the_x_or_the_y(self, target):
        accepted(drag(f"(<= {target} 5)"))

    @pytest.mark.parametrize("op", OTHER_OPS)
    def test_any_other_head(self, op):
        compile_error(drag(f"({op} c.x 5)"))

    def test_a_guard_that_is_not_a_form(self):
        compile_error(drag("true"))

    @pytest.mark.parametrize(
        "guard",
        [
            "t",
            "(let ((q true)) q)",
            "(let ((q (<= k 1))) q)",
            "(let ((q 1)) (= k q))",
            "(foreach i 2 (= k i))",
            "(foreach i 2 t)",
        ],
    )
    @pytest.mark.parametrize(
        "writer",
        [
            "(button b (move k (to 2)) {})",
            "(slider b k (from 0) (to 1) {})",
            "(canvas v s (on-click c (move k (to 1)) {}))",
        ],
    )
    def test_a_name_a_let_or_a_foreach_that_holds_no_comparison(self, guard, writer):
        before = "(real k 0) (bool t true) (scene s (circle c (r 1))) "
        accepted(before + writer.format("(let ((q 1)) (<= k q)) (foreach i 2 (<= k i))"))
        compile_error(before + writer.format(guard))

    def test_two_comparisons_joined_by_and(self):
        compile_error(drag("(and (<= c.x 5) (>= c.y 0))"))

    @pytest.mark.parametrize(
        "guard, before", [("(<= c.r 5)", ""), ("(<= d.x 5)", ""), ("(<= k 5)", "(real k 1) ")]
    )
    def test_a_container_that_the_writer_does_not_write_to(self, guard, before):
        compile_error(drag(guard, before=before))

    def test_the_limit_written_first(self):
        compile_error(drag("(>= 5 c.x)"))

    def test_a_guard_of_a_control(self):
        accepted(button("(<= k 2)"))

    def test_a_guard_of_a_slider(self):
        accepted("(real k 0) (slider sl k (from 0) (to 3) (<= k 2))")

    def test_a_guard_of_a_control_on_a_container_that_it_does_not_write_to(self):
        compile_error(button("(<= j 2)", "(real k 0) (real j 0) "))


PLAYED = "(real k 0) (real j 0) (movement m k (to 2)) "
ANIMATIONS = [
    "(animation go () (move k (to 2)))",
    "(animation go () (in-order (wait 1) (move k (to 2))))",
    "(animation one () (move k (to 2))) (animation go () (in-order (one) (wait 1)))",
]
SHAPES = "(scene s (circle c (r 1)) (circle d (r 1)) (group g (circle a (r 1)) (circle e (r 1)))) "
GROW = "(animation grow ((circle q)) (move q.r (to 2))) "


@rule("writer-guards")
class TestAnimationsAndDeclaredMovements:
    @pytest.mark.parametrize("kind", ["button", "play", "stepper"])
    @pytest.mark.parametrize("animation", ANIMATIONS)
    @pytest.mark.parametrize("effect", ["(go)", "(in-order (go) (wait 1))"])
    def test_the_container_that_an_animation_writes_to(self, kind, animation, effect):
        src = f"{PLAYED}{animation} ({kind} b {effect} "
        accepted(src + "(<= k 1))")
        accepted(src + "(<= k j))")
        rejected(src + "(<= j 1))")
        rejected(src + "(<= k (+ k 1)))")

    @pytest.mark.parametrize("effect", ["m", "(at-once m (wait 1))"])
    def test_the_container_that_a_declared_movement_writes_to(self, effect):
        accepted(f"{PLAYED}(button b {effect} (<= k 1))")
        rejected(f"{PLAYED}(button b {effect} (<= j 1))")

    def test_an_attribute_of_an_argument(self):
        src = SHAPES + GROW + "(button b (grow c) {})"
        accepted(src.format("(<= c.r 3)"))
        rejected(src.format("(<= d.r 3)"))
        rejected(src.format("(<= c.x 3)"))

    def test_an_attribute_of_an_argument_of_an_animation_in_an_animation(self):
        src = (
            SHAPES + GROW + "(animation two ((circle p)) (at-once (grow p))) (button b (two c) {})"
        )
        accepted(src.format("(<= c.r 3)"))
        rejected(src.format("(<= d.r 3)"))

    def test_a_default_of_a_parameter(self):
        src = SHAPES + (
            "(animation grow (((string (one-of 'x' 'y')) k 'x')) (move (. c k) (to 2)))"
            " (button b (grow) {})"
        )
        accepted(src.format("(<= c.x 3)"))
        rejected(src.format("(<= c.y 3)"))

    def test_a_foreach_in_an_animation(self):
        src = SHAPES + "(animation grow () (at-once (foreach p g.members (move p.r (to 2)))))"
        accepted(src + " (button b (grow) (<= a.r 3) (<= g.e.r 3))")
        rejected(src + " (button b (grow) (<= c.r 3))")
        rejected(src + " (button b (grow) (<= a.x 3))")

    def test_the_x_of_a_shape_whose_pos_an_animation_writes(self):
        src = SHAPES + "(animation go ((circle q)) (move q.pos (to [2 0]))) (button b (go c) {})"
        accepted(src.format("(<= c.x 1) (>= c.y 0)"))
        rejected(src.format("(<= c.r 1)"))

    def test_a_listener(self):
        src = SHAPES + GROW + "(canvas v s (on-click c (grow c) {}))"
        accepted(src.format("(<= c.r 3)"))
        rejected(src.format("(<= d.r 3)"))

    def test_a_listener_on_a_view(self):
        src = SHAPES + GROW + "(canvas v s (on-ready (grow c) {}))"
        accepted(src.format("(<= c.r 3)"))
        rejected(src.format("(<= d.r 3)"))


@rule("writer-guards")
class TestFunctionCalls:
    # A writer that calls a function writes to what the movements of the function's body write
    # to, with each parameter taken as its argument.

    @pytest.mark.parametrize("effect", ["(grow)", "(in-order (grow) (wait 1))"])
    def test_the_container_that_a_function_writes_to(self, effect):
        src = f"{PLAYED}(func[movement] grow () (move k (to 2))) (button b {effect} "
        accepted(src + "(<= k 1))")
        rejected(src + "(<= j 1))")

    def test_an_attribute_of_an_argument(self):
        src = SHAPES + "(func[movement] grow ((circle q)) (move q.r (to 2))) (button b (grow c) {})"
        accepted(src.format("(<= c.r 3)"))
        rejected(src.format("(<= d.r 3)"))


@rule("writer-guards")
class TestParts:
    @pytest.mark.parametrize("target", ["pt.x", "pt[0]"])
    @pytest.mark.parametrize("guard", ["pt.x", "pt[0]"])
    def test_the_x_of_a_point(self, target, guard):
        src = f"(point pt [0 0]) (slider sl {target} (from 0) (to 1) "
        accepted(src + f"(<= {guard} 1))")
        accepted(src + f"(<= {guard} pt.y))")
        rejected(src + "(<= pt.y 1))")
        rejected(src + f"(<= {guard} (* 2 pt.x)))")
        rejected(src + f"(<= {guard} (dist pt [0 0])))")

    @pytest.mark.parametrize("target", ["rc.v.x", "rc.v[0]", "rc.v"])
    @pytest.mark.parametrize("guard", ["rc.v.x", "rc.v[0]"])
    def test_the_x_of_a_point_in_a_record(self, target, guard):
        writer = (
            "(button b (move rc.v (to [1 1])) {})"
            if target == "rc.v"
            else f"(slider sl {target} (from 0) (to 1) {{}})"
        )
        src = "(record rc (point v [0 0]) (real w 1)) " + writer
        accepted(src.format(f"(<= {guard} 1)"))
        accepted(src.format(f"(<= {guard} rc.v.y)"))
        rejected(src.format(f"(<= {guard} (* 2 rc.v.x))"))
        rejected(src.format("(<= rc.w 1)"))
        if target != "rc.v":
            rejected(src.format("(<= rc.v.y 1)"))

    def test_a_movement_of_a_whole_point(self):
        src = "(point pt [0 0]) (button b (move pt (to [1 1])) {})"
        accepted(src.format("(<= pt.x 1) (<= pt.y 1)"))
        rejected(src.format("(<= pt.x (* 2 pt[0]))"))

    def test_a_limit_that_reads_a_point_through_a_bound_container(self):
        src = "(point pt [0 0]) (real w (* 2 {})) (slider sl pt.x (from 0) (to 1) (<= pt.x w))"
        accepted(src.format("pt.y"))
        rejected(src.format("pt.x"))
        rejected(src.format("pt[0]"))

    @pytest.mark.parametrize("target", ["(. (. c 'pos') 0)", "(. (. c 'pos') 'x')", "c.pos.x"])
    @pytest.mark.parametrize("guard", ["c.x", "c.pos[0]", "c.pos.x"])
    def test_the_x_of_the_pos_of_a_shape(self, target, guard):
        src = f"{SHAPES}(slider w {target} (from 0) (to 1) "
        accepted(src + f"(<= {guard} 1))")
        accepted(src + f"(<= {guard} c.y))")
        rejected(src + "(<= c.y 1))")
        rejected(src + f"(<= {guard} (* 2 c.x)))")

    @pytest.mark.parametrize("target", ["c.pos.x", "c.pos[0]"])
    def test_the_x_of_a_pos_is_a_target_only_when_it_is_free(self, target):
        src = (
            "(real k 1) (scene s (circle c (r 1) (x {}))) " + f"(slider w {target} (from 0) (to 1))"
        )
        accepted(src.format("free@k"))
        rejected(src.format("(* 2 k)"))

    @pytest.mark.parametrize("guard", ["g.a.r", "g[0].r", "g[-2].r"])
    def test_an_attribute_of_a_member(self, guard):
        for target in ["g.a.r", "g[0].r", "g.r"]:
            src = f"{SHAPES}(button b (move {target} (to 2)) "
            accepted(src + f"(<= {guard} 1))")
            accepted(src + f"(<= {guard} c.r))")
            rejected(src + f"(<= {guard} (* 2 g.a.r)))")
        rejected(f"{SHAPES}(button b (move g.e.r (to 2)) (<= {guard} 1))")

    @pytest.mark.parametrize("movement", ["(move p.r (to 2))", "(grow p)"])
    def test_a_shape_that_a_foreach_around_the_writer_names(self, movement):
        src = f"{SHAPES}{GROW}(canvas v s (foreach p g.members (on-click p {movement} {{}})))"
        accepted(src.format("(<= p.r 3)"))
        accepted(src.format("(<= p.r c.r)"))
        rejected(src.format("(<= p.x 3)"))
        rejected(src.format("(<= a.r 3)"))
        rejected(src.format("(<= p.r (* 2 p.r))"))
        rejected(src.format("(<= p.r a.r)"))

    def test_the_x_of_a_shape_that_a_foreach_around_the_writer_names(self):
        accepted(SHAPES + "(canvas v s (foreach p g.members (on-drag p p.pos (<= p.x 3))))")
        rejected(SHAPES + "(canvas v s (foreach p g.members (on-drag p p.pos (<= p.r 3))))")

    def test_a_member_by_an_index_that_is_known_in_each_copy(self):
        src = SHAPES + "(foreach i 2 (button @'b-{i}' (move TARGET (to 2)) (<= g[i].r 3)))"
        accepted(src.replace("TARGET", "g.r"))
        rejected(src.replace("TARGET", "g[0].r"))

    def test_a_foreach_of_guards_over_the_members_of_a_group(self):
        accepted(SHAPES + "(button b (move g.r (to 2)) (foreach p g.members (>= p.r 1)))")
        rejected(SHAPES + "(button b (move c.r (to 2)) (foreach p g.members (>= p.r 1)))")
        rejected(SHAPES + "(button b (move g.r (to 2)) (foreach p g.members (>= p.r p.r)))")

    def test_a_foreach_of_guards_over_the_members_is_written_as_each_guard(self):
        src = SHAPES + "(button b (move g.r (to 2)) {})"
        each = mtpc(src.format("(foreach p g.members (>= p.r 1))"))
        by_hand = mtpc(src.format("(>= a.r 1) (>= e.r 1)"))
        assert obj(each, "b")["guards"] == obj(by_hand, "b")["guards"]

    def test_a_member_by_an_index_that_is_known_only_while_drawing(self):
        src = SHAPES + "(int i 0 (>= 0) (<= 1)) (button b (move g.r (to 2)) (<= {} {}))"
        rejected(src.format("g[i].r", 3))
        rejected(src.format("a.r", "g[i].r"))

    def test_a_point_whose_name_is_built(self):
        src = "(foreach i 2 (point @'p-{i}' [0 0])) (slider w TARGET (from 0) (to 1) (<= GUARD 1))"
        for target in ["@'p-{0}'.x", "p-0.x"]:
            here = src.replace("TARGET", target)
            accepted(here.replace("GUARD", "p-0.x"))
            accepted(here.replace("GUARD", "@'p-{0}'.x"))
            rejected(here.replace("GUARD", "p-0.y"))
            rejected(here.replace("GUARD", "p-1.x"))

    @pytest.mark.parametrize(
        "guard",
        ["(foreach i 1 (<= t-3 1))", "(let ((q 1)) (<= t-3 q))", "(foreach i 1 (<= @'t-{3}' 1))"],
    )
    def test_a_let_or_a_foreach_of_guards_that_names_a_copy(self, guard):
        src = "(foreach i 4 (real @'t-{i}' 0)) (button b (move t-3 (to 2)) GUARD)"
        by_hand = mtpc(src.replace("GUARD", "(<= t-3 1)"))
        each = mtpc(src.replace("GUARD", guard))
        assert obj(each, "b")["guards"] == obj(by_hand, "b")["guards"]

    def test_a_foreach_of_guards_over_the_copies(self):
        src = (
            "(foreach i 4 (real @'t-{i}' 0))"
            " (button b (at-once (foreach i 4 (move @'t-{i}' (to 2)))) GUARD)"
        )
        each = mtpc(src.replace("GUARD", "(foreach i 4 (<= @'t-{i}' (+ i 1)))"))
        by_hand = mtpc(src.replace("GUARD", "(<= t-0 1) (<= t-1 2) (<= t-2 3) (<= t-3 4)"))
        assert obj(each, "b")["guards"] == obj(by_hand, "b")["guards"]

    def test_a_guard_in_a_foreach_compares_numbers(self):
        compile_error(button("(foreach i 1 (<= k 'a'))"))

    @pytest.mark.parametrize(
        "declared", ["(list[int] l {1 2})", "((list[int] (length 2)) l {1 2})"]
    )
    @pytest.mark.parametrize(
        "writer",
        [
            "(int n 0 (>= 0) (<= 1)) (button b (move l (to {2 2})) (<= l[n] 3))",
            "(select se l[1] (opt 1) (opt 2) (<= l[0] 3))",
            "(button b (move l (to {2 2})) (<= l[0] 3))",
        ],
    )
    def test_an_item_of_a_list(self, declared, writer):
        # An item of a list is not a container, whether or not the length of the list can change,
        # so a guard may limit it only when it is the target of the writer.
        with pytest.raises(CompileError) as e:
            accepted(f"{declared} {writer}")
        assert e.value.rules == ("writer-guards",)
        assert "a guard compares a container that the writer writes to" in str(e.value)

    @pytest.mark.parametrize(
        "src",
        [
            "(list[point] ps {[0 0]}) (button b (move ps (to {[1 1]})) (<= ps[0].x 3))",
            "(list[point] ps {[0 0]}) (button b (move ps (to {[1 1]})) (<= ps[0][1] 3))",
            "(record rr (list[real] xs {1 2})) (button b (move rr.xs (to {2 2})) (<= rr.xs[0] 3))",
        ],
    )
    def test_an_item_of_a_list_of_points_or_of_an_attribute(self, src):
        # Neither an item of a list nor the x of an item is a container (Rule target-containers).
        with pytest.raises(CompileError) as e:
            accepted(src)
        assert e.value.rules == ("writer-guards",)
        assert "a guard compares a container that the writer writes to" in str(e.value)

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (line ln (from [0 0]) (to [1 1])))"
            " (slider w ln.from.x (from 0) (to 1) (<= ln.from.x 0.5))",
            "(point p [0 0]) (button b (move p (to [1 1])) (<= p.x 3))",
            "(point p [0 0]) (button b (move p (to [1 1])) (<= p[1] 3))",
            "(record rr (point q [0 0])) (button b (move rr.q (to [1 1])) (<= rr.q.x 3))",
        ],
    )
    def test_the_x_or_the_y_of_a_point_held_by_a_variable_or_an_attribute(self, src):
        accepted(src)

    def test_the_x_of_a_polyline(self):
        # The x and the y of a polyline both stand for its points (Rule target-containers), and
        # neither is a container, so a guard limits only the target itself.
        src = "(scene s (polyline p (points {[0 0] [1 1]}))) (slider w p.x (from 0) (to 1) "
        accepted(src + "(<= p.x 1))")
        accepted(src + "(<= p.pos.x 1))")
        rejected(src + "(<= p.y 1))")
        rejected(src + "(<= p.x (+ 1 p.x)))")
        rejected(src + "(<= p.x (+ 1 p.y)))")

    @pytest.mark.parametrize(
        "shape",
        [
            "(polyline p (points {[0 0] [1 1]}))",
            "(polygon p (points {[0 0] [1 0] [1 1]}))",
            "(bezier p (from [0 0]) (to [1 1]) (controls {[0 1]}))",
            "(line p (from [0 0]) (to [1 1]))",
            "(triangle p (a [0 0]) (b [1 0]) (c [1 1]))",
        ],
    )
    def test_the_x_or_the_y_of_a_shape_with_points(self, shape):
        # The x and the y of these shapes are not containers (Rule target-containers).
        scene = f"(scene s {shape}) "
        for target in ["p.x", "p.y"]:
            src = scene + f"(slider w {target} (from 0) (to 1) GUARD)"
            other = "p.y" if target == "p.x" else "p.x"
            accepted(src.replace("GUARD", f"(<= {target} 1)"))
            with pytest.raises(CompileError) as e:
                accepted(src.replace("GUARD", f"(<= {other} 1)"))
            assert e.value.rules == ("writer-guards",)
        src = scene + "(button b (move p.pos (to [1 1])) GUARD)"
        rejected(src.replace("GUARD", "(<= p.x 1)"))
        rejected(src.replace("GUARD", "(<= p.y 1)"))

    @pytest.mark.parametrize("shape", ["line", "bezier"])
    def test_an_end_of_a_shape_whose_x_is_written(self, shape):
        src = f"(scene s ({shape} p (from [0 0]) (to [1 1]))) (slider w p.x (from 0) (to 1) "
        accepted(src + "(<= p.from.x 1))")
        accepted(src + "(<= p.to.x 1))")
        rejected(src + "(<= p.from.y 1))")

    @pytest.mark.parametrize(
        "src, guard, target",
        [
            (
                "(scene s (polyline p (points {[0 0] [1 1]})))"
                " (slider w p.x (from 0) (to 1) (<= p.y 1))",
                "p.y",
                "p.x",
            ),
            ("(real k 0) (real j 0) (button b (move k (to 3)) (<= j 2))", "j", "k"),
            (
                "(scene s (circle c (r 1)) (circle d (r 1)))"
                " (animation grow ((circle q)) (move q.r (to 2))) (button b (grow c) (<= d.r 3))",
                "d.r",
                "c.r",
            ),
        ],
    )
    def test_the_error_names_the_guard_and_the_target(self, src, guard, target):
        with pytest.raises(CompileError) as e:
            accepted(src)
        assert e.value.rules == ("writer-guards",)
        assert f"the guard limits {guard}," in e.value.msg
        assert f"the target of the writer ({target})" in e.value.msg


@rule("writer-guards")
class TestLimits:
    @pytest.mark.parametrize(
        "guard, before",
        [
            ("(<= c.x 5)", ""),
            ("(<= c.x k)", "(real k 1) "),
            ("(<= c.x (+ c.y 1))", ""),
            ("(<= c.x d.x)", ""),
        ],
    )
    def test_a_limit_that_does_not_depend_on_the_target(self, guard, before):
        accepted(drag(guard, before=before))

    @pytest.mark.parametrize("guard", ["(<= c.x c.x)", "(<= c.x (+ c.x 1))", "(<= c.y c.pos.y)"])
    def test_a_limit_that_reads_the_target(self, guard):
        compile_error(drag(guard))

    @pytest.mark.parametrize(
        "src",
        [
            "(scene s (circle c (r 1)) (circle d (r 1) (x c.x)))"
            " (canvas v s (on-drag c c.pos (<= c.x d.x)))",
            "(scene s (circle c (r 1))) (real m (+ c.x 1))"
            " (canvas v s (on-drag c c.pos (<= c.x m)))",
            "(real k 0) (real j (* 2 k)) (button b (move k (to 3) (duration 1)) (<= k j))",
        ],
    )
    def test_a_limit_that_reads_the_target_through_a_bound_container(self, src):
        compile_error(src)

    LIMITS = (
        "(real k 1) (real j 1) (scene s (group g (circle a (r 1)) (circle e (r 1)))"
        " (circle z (r 1))) (func reads-k ((real x)) (+ x k)) (func reads-j ((real x)) (+ x j))"
        " (func radius ((circle q)) q.r) (func through ((real x)) (reads-k x))"
        " (func topmost ((circle q)) (. (top q) 'y')) (real bound-k (reads-k 2))"
    )

    @pytest.mark.parametrize(
        "target, limit",
        [
            ("k", "(reads-k 2)"),
            ("k", "(through 2)"),
            ("k", "bound-k"),
            ("k", "(sum (map {1 2} reads-k))"),
            ("k", "(sum (map {1 2} (fn ((real x)) (+ x k))))"),
            ("z.r", "(radius z)"),
            ("z.r", "(sum (map {a z} radius))"),
            ("a.r", "(sum (map g.members (fn ((circle q)) q.r)))"),
            ("a.r", "(sum (map g.members radius))"),
            ("a.r", "(radius g[0])"),
            ("z.y", "(. (top z) 'y')"),
            ("z.r", "(. (top z) 'y')"),
            ("z.y", "(topmost z)"),
            ("a.y", "(. (top g) 'y')"),
        ],
    )
    def test_a_limit_that_reads_the_target_through_a_function(self, target, limit):
        guard = f"(slider w {target} (from 0) (to 1) (<= {target} {limit}))"
        compile_error(f"{self.LIMITS} {guard}")

    @pytest.mark.parametrize(
        "target, limit",
        [
            ("k", "(reads-j 2)"),
            ("k", "(sum (map {1 2} reads-j))"),
            ("z.r", "(radius a)"),
            ("z.r", "(sum (map g.members radius))"),
            ("a.x", "(sum (map g.members radius))"),
            ("a.r", "(radius g[1])"),
            ("a.opacity", "(. (top a) 'y')"),
            ("a.y", "(topmost z)"),
            ("z.y", "(. (top g) 'y')"),
        ],
    )
    def test_a_limit_that_reads_other_containers_through_a_function(self, target, limit):
        guard = f"(slider w {target} (from 0) (to 1) (<= {target} {limit}))"
        accepted(f"{self.LIMITS} {guard}")

    def test_a_limit_that_calls_a_function_that_calls_itself(self):
        src = (
            "(real k 1) (func[int] f ((int n)) (if (< n 1) 0 (+ READ (f (- n 1)))))"
            " (slider w k (from 0) (to 1) (<= k (f 2)))"
        )
        accepted(src.replace("READ", "1"))
        compile_error(src.replace("READ", "(round k)"))
