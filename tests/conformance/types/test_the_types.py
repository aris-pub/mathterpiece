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
            " (func f ((on-click l)) 1) (real v (f sl))"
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
