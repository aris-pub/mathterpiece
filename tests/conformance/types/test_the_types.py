"""Conformance tests of the rule the-types (docs/spec/types.md)."""

from ._shared import accepted, compile_error, pytest, rule, same_meaning


@rule("the-types")
class TestTheTypes:
    def test_the_type_colormap(self):
        same_meaning(
            "(func f ((colormap m)) (m 0.5)) (colormap cm {#'red' #'blue'}) (color v (f cm))",
            "(func f ((func[real color] m)) (m 0.5)) (colormap cm {#'red' #'blue'})"
            " (color v (f cm))",
        )

    def test_unit_is_a_built_in_type(self):
        compile_error("(unit k 2)")
        accepted("(unit k 0.5)")

    def test_ease_is_a_built_in_type(self):
        # An ease is a function, so it is the type of a parameter, and no variable holds one
        # (Rule function-types).
        accepted("(func at-half ((ease e)) (e 0.5)) (real v (at-half (fn ((unit t)) t)))")

    def test_bezier_is_a_shape_type(self):
        accepted("(scene s (bezier b (from [0 0]) (to [1 1])))")

    def test_curve_is_a_built_in_type(self):
        # A curve is a function, so it is the type of a parameter, and no variable holds one
        # (Rule function-types).
        accepted("(func start ((curve c)) (c 0)) (point v (start (fn ((real t)) [t t])))")

    @pytest.mark.parametrize(
        "head",
        """on-drag on-pointermove on-click on-release on-dragstart on-dragend on-enter on-leave
        on-view on-ready on-live on-quiet on-show on-hide""".split(),
    )
    def test_each_listener_head_is_a_type(self, head):
        accepted(f"(func f (({head} r)) 1)")

    def test_the_listeners_of_one_kind_are_listeners_and_writers(self):
        accepted("(func g ((listener l)) 1) (func f ((on-click r)) (g r))")
        accepted("(func g ((writer l)) 1) (func f ((on-click r)) (g r))")

    def test_the_listeners_of_one_kind_are_not_those_of_another(self):
        compile_error("(func g ((on-drag l)) 1) (func f ((on-click r)) (g r))")

    def test_a_slider_is_not_a_listener_of_a_kind(self):
        compile_error(
            "(scene s (circle c (r 1))) (slider sl c.r (from 0) (to 3))"
            " (func f ((on-click l)) 1) (readout v f'{(f sl)}')"
        )

    @pytest.mark.parametrize(
        "src",
        [
            "(func[real] f ((on-pointermove r)) 1)",
            "(real k 0) (animation a ((on-pointermove r)) (move k (to 1) (duration 1)))",
            "(motif m ((on-pointermove r)) (circle c))",
            "(func g ((on-drag l)) 1) (func f ((on-drag r)) (g r))",
        ],
    )
    def test_a_listener_type_in_every_list_of_parameters(self, src):
        accepted(src)


ROW = "(scene s (KIND g (circle a (r 1)) (circle b (r 2)))) "


@rule("the-types")
class TestARowAndAColumnAreGroups:
    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    @pytest.mark.parametrize(
        "src",
        [
            "(real v g)",
            "(real v (+ g 1))",
            "(real v g.nope)",
            "(func f ((circle q)) 1) (real v (f g))",
            "(func f ((real q)) 1) (real v (f g))",
            "(string v g.shift-x)",
            "(real v g.r)",
        ],
    )
    def test_what_is_an_error_for_a_group(self, kind, src):
        compile_error(ROW.replace("KIND", kind) + src)

    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    @pytest.mark.parametrize(
        "src",
        [
            "(func f ((group q)) 1) (real v (f g))",
            "(func f ((shape q)) 1) (real v (f g))",
            "(func f ((group q)) q.shift-x) (real v (f g))",
            "(real v g.shift-x)",
            "(list[real] v g.r)",
            "(real v g.a.r)",
            "(real v g[1].r)",
            "(int v g.members.length)",
            "(bool v (is g group))",
        ],
    )
    def test_what_is_allowed_for_a_group(self, kind, src):
        accepted(ROW.replace("KIND", kind) + src)

    @pytest.mark.parametrize("kind", ["row", "column"])
    def test_the_gap_of_a_row_and_a_column(self, kind):
        accepted(ROW.replace("KIND", kind) + "(real v g.gap)")
        compile_error(ROW.replace("KIND", kind) + "(color v g.gap)")

    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    def test_built_names_and_members_of_a_group(self, kind):
        src = (
            "(scene s (foreach k 2 (KIND @'g-{k}' (circle_ (r 1))))"
            " (group h (KIND j (circle_ (r 1)))))"
        ).replace("KIND", kind)
        accepted(
            src + " (func f ((group q)) 1) (real v (f g-1)) (real w (f h.j)) (real u (f h[0]))"
        )
        for read in ("g-1", "h.j", "h[0]"):
            compile_error(src + f" (real v {read})")

    @pytest.mark.parametrize("kind", ["group", "row", "column"])
    def test_a_foreach_over_a_group(self, kind):
        src = ROW.replace("KIND", kind)
        compile_error(src + "(foreach m g (readout @'r-{m.name}' f'{m.r}'))")
        accepted(src + "(foreach m g.members (readout @'r-{m.name}' f'{m.r}'))")


@rule("the-types")
class TestNoneAsADeclaredType:
    @pytest.mark.parametrize(
        "src",
        [
            "(func f ((none x)) 1)",
            "(motif m ((none q)) (circle c))",
            "(real v ((fn ((none x)) 1) none))",
            "(type t none) (t a none)",
            "(var x none none)",
        ],
    )
    def test_no_declaration_and_no_parameter_has_the_type_none(self, src):
        compile_error(src)
