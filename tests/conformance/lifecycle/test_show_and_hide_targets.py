"""Conformance tests of the rule show-and-hide-targets (docs/spec/lifecycle.md)."""

from ._shared import accepted, appear, compile_error, pytest, rule, shown

KINDS = pytest.mark.parametrize("kind", ["on-show", "on-hide"])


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
