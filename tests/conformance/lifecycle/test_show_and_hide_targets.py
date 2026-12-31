"""Conformance tests of the rule show-and-hide-targets (docs/spec/lifecycle.md)."""

from ._shared import EACH, accepted, appear, compile_error, in_a_foreach, pytest, rule, shown

KINDS = pytest.mark.parametrize("kind", ["on-show", "on-hide"])
OVER = pytest.mark.parametrize("over", EACH)
HOW = pytest.mark.parametrize("how", ["inline", "an animation", "an animation in an animation"])


@rule("show-and-hide-targets")
class TestShowAndHideTargets:
    @KINDS
    def test_a_movement_that_writes_to_another_attribute_of_its_source(self, kind):
        accepted(shown(f"({kind} c {appear('c', extra=' (move c.r (to 2) (duration 1))')})"))

    @KINDS
    def test_a_movement_that_writes_to_an_attribute_of_a_member_of_its_source(self, kind):
        accepted(shown(f"({kind} g {appear('a', 'e', extra=' (move a.r (to 2) (duration 1))')})"))

    @KINDS
    def test_a_movement_that_writes_to_a_variable(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))
        compile_error(shown(f"({kind} c {appear('c', extra=' (move k (to 2) (duration 1))')})"))

    @KINDS
    def test_a_movement_that_writes_to_another_shape(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))
        compile_error(shown(f"({kind} c {appear('c', extra=' (move d.r (to 2) (duration 1))')})"))

    @KINDS
    def test_a_movement_of_a_member_that_writes_to_its_group(self, kind):
        accepted(shown(f"({kind} a {appear('a')})"))
        compile_error(shown(f"({kind} a {appear('a', extra=' (move e.r (to 2) (duration 1))')})"))

    @KINDS
    def test_a_movement_on_the_name_of_a_foreach(self, kind):
        accepted(shown(f"(foreach q {{c d}} ({kind} q {appear('q')}))"))
        accepted(
            shown(
                f"(foreach q {{c d}} ({kind} q"
                f" {appear('q', extra=' (move q.r (to 2) (duration 1))')}))"
            )
        )

    @KINDS
    def test_a_movement_on_the_name_of_a_foreach_that_writes_elsewhere(self, kind):
        for target in ("k", "a.r"):
            extra = f" (move {target} (to 2) (duration 1))"
            compile_error(shown(f"(foreach q {{c d}} ({kind} q {appear('q', extra=extra)}))"))

    @KINDS
    @OVER
    @HOW
    def test_a_movement_in_a_foreach_that_writes_only_to_its_source(self, kind, over, how):
        accepted(in_a_foreach(over, kind, appear("X"), how))
        own = appear("X", extra=" (move X.r (to 2) (duration 1))")
        accepted(in_a_foreach(over, kind, own, how))

    @KINDS
    @OVER
    @HOW
    @pytest.mark.parametrize("target", ["k", "z.r"])
    def test_a_movement_in_a_foreach_that_writes_elsewhere(self, kind, over, how, target):
        body = appear("X", extra=f" (move {target} (to 2) (duration 1))")
        compile_error(in_a_foreach(over, kind, body, how))

    @KINDS
    def test_an_animation_in_a_foreach_that_moves_the_shape_of_another_copy(self, kind):
        compile_error(
            shown(
                f"(foreach q {{c d}} ({kind} q (at-once (enter q) (enter d))))",
            ).replace("(canvas", f"(animation enter ((circle x)) {appear('x')}) (canvas")
        )
