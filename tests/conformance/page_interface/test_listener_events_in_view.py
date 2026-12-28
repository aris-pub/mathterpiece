"""Conformance tests of the rule listener-events-in-view (docs/spec/page-interface.md): what the
compiler writes for the view of a listener."""

import pytest

from ..support import mtpc

rule = pytest.mark.rule

SRC = (
    "(real k 0) (scene s (circle c (r 1)))"
    " (canvas v s (on-click c (jump k 1)) (on-view (jump k 2))) (canvas w s)"
)


@rule("listener-events-in-view")
class TestListenerEventsInView:
    def test_a_listener_on_a_shape_names_the_one_view_whose_body_holds_it(self):
        d = mtpc(SRC)
        listener = next(o for o in d["objects"] if o["kind"] == "on-click")
        assert listener["parent"] == d["names"]["v"]

    def test_a_listener_on_its_view_names_that_view(self):
        d = mtpc(SRC)
        listener = next(o for o in d["objects"] if o["kind"] == "on-view")
        assert listener["parent"] == d["names"]["v"]
