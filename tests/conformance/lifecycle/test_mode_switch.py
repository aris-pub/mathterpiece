"""Conformance tests of the rule mode-switch (docs/spec/lifecycle.md): what the compiler writes for
the listeners that the switch of a view triggers. What a press on the switch does is a matter of the
runtime."""

from ._shared import MOVE, SCENE, canvas, mtpc, pytest, rule


def views(d: dict, kind: str) -> list:
    return [d["objects"][o["parent"]]["name"] for o in d["objects"] if o["kind"] == kind]


@rule("mode-switch")
class TestModeSwitch:
    def test_each_on_live_and_on_quiet_names_its_view(self):
        d = mtpc(canvas(f"(on-live {MOVE})", f"(on-live {MOVE})", f"(on-quiet {MOVE})"))
        assert views(d, "on-live") == ["v", "v"] and views(d, "on-quiet") == ["v"]

    @pytest.mark.parametrize("view", ["(readout r 'x' {})", "(display r f {})"])
    def test_a_readout_and_a_display_may_hold_them(self, view):
        d = mtpc(SCENE + view.format(f"(on-live {MOVE}) (on-quiet {MOVE})"))
        assert views(d, "on-live") == ["r"] and views(d, "on-quiet") == ["r"]
