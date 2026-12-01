"""Conformance tests of the rule one-show-and-hide-per-shape (docs/spec/lifecycle.md)."""

from ._shared import GROUPS, SCENE, accepted, appear, compile_error, pytest, rule, shown


@rule("one-show-and-hide-per-shape")
class TestOneShowAndHidePerShape:
    @GROUPS
    @pytest.mark.parametrize("kind", ["on-show", "on-hide"])
    def test_two_listeners_of_one_kind_with_one_source(self, kind):
        accepted(shown(f"({kind} c {appear('c')})"))
        compile_error(shown(f"({kind} c {appear('c')}) ({kind} c {appear('c')})"))

    @GROUPS
    def test_an_on_show_and_an_on_hide_with_one_source(self):
        accepted(shown(f"(on-show c {appear('c')}) (on-hide c {appear('c')})"))

    @GROUPS
    def test_two_listeners_of_one_kind_with_two_sources(self):
        accepted(shown(f"(on-show c {appear('c')}) (on-show d {appear('d')})"))

    @GROUPS
    def test_a_listener_on_a_group_and_one_on_a_member(self):
        accepted(shown(f"(on-show g {appear('a', 'e')}) (on-show a {appear('a')})"))

    @GROUPS
    def test_one_listener_of_one_kind_in_each_of_two_canvases(self):
        accepted(
            f"{SCENE}(canvas v (when show c) (on-show c {appear('c')}))"
            f" (canvas w (when show c) (on-show c {appear('c')}))"
        )
