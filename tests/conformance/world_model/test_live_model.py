"""Conformance tests of the rule live-model (docs/spec/world-model.md).

The runtime builds the live model, so these tests check what the compiled model holds for it: the
value with which each free container starts, from which the runtime takes the first current
value of each container."""

from ..support import held
from ._shared import mtpc, obj, rule

SOURCE = (
    "(real a 1 (>= 0)) (string t 'x') (bool on false) (point p [1 2])"
    " (scene s (circle c (r 2) (fill #'ff0000')) (line l (from [0 0]) (to [3 4])))"
)


@rule("live-model")
class TestLiveModel:
    def test_each_free_container_starts_with_the_value_of_the_source(self):
        d = mtpc(SOURCE)
        assert held(obj(d, "a")["value"]["free"]) == 1
        assert held(obj(d, "t")["value"]["free"]) == "x"
        assert held(obj(d, "on")["value"]["free"]) is False
        assert held(obj(d, "p")["value"]["free"]) == [1, 2]
        assert held(obj(d, "c")["attrs"]["r"]["free"]) == 2
        assert held(obj(d, "l")["attrs"]["to"]["free"]) == [3, 4]
