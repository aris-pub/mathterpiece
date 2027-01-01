"""Conformance tests of the rule show-and-hide-movements (docs/spec/lifecycle.md)."""

from ._shared import EACH, accepted, appear, compile_error, in_a_foreach, pytest, rule, shown

KINDS = pytest.mark.parametrize("kind", ["on-show", "on-hide"])
OVER = pytest.mark.parametrize("over", EACH)
HOW = pytest.mark.parametrize("how", ["inline", "an animation", "an animation in an animation"])


@rule("show-and-hide-movements")
class TestShowAndHideMovements:
    @KINDS
    def test_a_movement_that_writes_to_the_drawn_and_the_opacity_of_its_source(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))

    @KINDS
    def test_a_movement_that_leaves_out_the_drawn(self, kind):
        compile_error(shown(f"({kind} c (move c.opacity (to 1) (duration 1)))"))

    @KINDS
    def test_a_movement_that_leaves_out_the_opacity(self, kind):
        compile_error(shown(f"({kind} c (move c.drawn (to 1) (duration 1)))"))

    @KINDS
    def test_a_group_whose_movement_writes_through_the_group(self, kind):
        accepted(shown(f"({kind} g {appear('g')})"))

    @KINDS
    def test_a_group_whose_movement_writes_to_each_member(self, kind):
        accepted(shown(f"({kind} g {appear('a', 'e')})"))

    @KINDS
    def test_a_group_whose_movement_leaves_out_a_member(self, kind):
        accepted(shown(f"({kind} g {appear('a', 'e')})"))
        compile_error(shown(f"({kind} g {appear('a')})"))
        compile_error(
            shown(
                f"({kind} g (at-once (move g.drawn (to 1) (duration 0))"
                " (move a.opacity (to 1) (duration 1))))"
            )
        )

    @KINDS
    def test_a_member_named_through_its_group(self, kind):
        accepted(shown(f"({kind} g.a {appear('g.a')})"))
        compile_error(shown(f"({kind} g.a (move g.a.r (to 1) (duration 1)))"))
        compile_error(shown(f"({kind} g.a (move g.a.drawn (to 1) (duration 1)))"))

    @KINDS
    @pytest.mark.parametrize("source", ["g.members[0]", "g[0]", "g.members[-2]", "{a e}[0]"])
    def test_a_source_written_with_an_index(self, kind, source):
        accepted(shown(f"({kind} {source} {appear('a')})"))
        if source.startswith("g"):
            accepted(shown(f"({kind} {source} {appear(source)})"))
        compile_error(shown(f"({kind} {source} {appear('e')})"))
        compile_error(shown(f"({kind} {source} (move a.r (to 1) (duration 1)))"))

    @KINDS
    @OVER
    @HOW
    @pytest.mark.parametrize("written", ["drawn", "opacity"])
    def test_a_movement_in_a_foreach_that_writes_to_one_of_the_two(self, kind, over, how, written):
        compile_error(in_a_foreach(over, kind, f"(move X.{written} (to 1) (duration 1))", how))

    @KINDS
    @pytest.mark.parametrize("use", ["(fade c)", "(run fade c)", "(at-once (run fade c))"])
    def test_a_movement_that_a_function_evaluates_to(self, kind, use):
        run = "(func[movement] run ((func[circle movement] p) (circle x)) (p x)) "
        fade = f"(func[movement] fade ((circle w)) {appear('w')}) {run}"
        accepted(fade + shown(f"({kind} c {use})"))
        half = f"(func[movement] fade ((circle w)) (move w.drawn (to 1) (duration 1))) {run}"
        compile_error(half + shown(f"({kind} c {use})"))
