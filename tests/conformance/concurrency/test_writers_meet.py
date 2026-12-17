"""Conformance tests of the rule writers-meet (docs/spec/concurrency.md).

What the runtime does when two writers meet is checked with the runtime. The compiler accepts two
writers that write to one container, and writes that container as the target of each."""

from ._shared import SCENE, mtpc, rule


@rule("writers-meet")
class TestWritersMeet:
    def test_a_button_and_a_slider_that_write_to_one_variable(self):
        d = mtpc(SCENE + "(button b (move k (to 1) (duration 1))) (slider w k (from 0) (to 1))")
        k = d["names"]["k"]
        (slider,) = [o for o in d["objects"] if o["kind"] == "slider"]
        (button,) = [o for o in d["objects"] if o["kind"] == "button"]
        assert slider["target"] == [k, None]
        (kind, target, *_) = d["objects"][button["animation"]]["steps"]
        assert (kind, target) == ("move", [k, None])
