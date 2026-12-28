"""Tells the helpers of the conformance tests which rules the running test cites."""

import pytest

from . import support


@pytest.fixture(autouse=True)
def cited_rules(request):
    support.cited = {label for mark in request.node.iter_markers("rule") for label in mark.args}
    yield
    support.cited = set()
