import os

import pytest


def pytest_collection_modifyitems(items):
    """With MTP_MIDDLE=1, a strict xfail that passes is reported as XPASS and not as a failure:
    the steps of the new compiler follow rules that the old compiler breaks."""
    if os.environ.get("MTP_MIDDLE") != "1" and os.environ.get("MTP_NEW") != "1":
        return
    for item in items:
        for mark in item.iter_markers("xfail"):
            if mark.kwargs.get("strict"):
                item.add_marker(
                    pytest.mark.xfail(reason=mark.kwargs.get("reason", ""), strict=False),
                    append=False,
                )
                break
